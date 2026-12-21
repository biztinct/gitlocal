# -*- coding: utf-8 -*-
"""OPENROLE P1 — the guided "Open a role" screen, server side.

ONE FACADE, `pb.hiring.role.studio`, behind the client action
`pb_hiring_role_studio` (`static/src/js/role_studio.js`). It follows the
Leave policies studio (`pb_leave_setup/models/policy_studio.py`): `blank()`
for a new role, `save(False, vals)` creates it, later saves write it, every
refusal comes back as `{ok: False, step, field, message}` already worded for
the person — and `step` is the step KEY in this programme (G-5).

THE DRAFT IS A REAL ROLE (DR2). Created when step 1 is first left, in
`state='setup'` with `request_state='none'`, so it shows on the board as
"Being set up". Nothing is emailed until Open: create passes `recruiter_id`
(chosen, else the country rule's, else the opener), which is the seam that
keeps `_assign_recruiter(tell=True)` quiet (FACTS §1.3 row 4).

SIGN-OFF IS FOUR PLAIN CHOICES (DR4, OD1, OD2), stored on the role in
`pb_signoff_path` and acted on ONLY by `open()`:

  * ``ask``      — `_ask()` the hiring manager (request → asked);
  * ``figures``  — the role carries the send-in checklist; `open()` makes sure
                   one interview round exists (stop-gap until P3) and calls
                   `_request_send_in()`;
  * ``agreed``   — agreed outside the system: a talent lead's own press marks
                   the request agreed; a recruiter's press gives each talent
                   lead one to-do and `confirm_agreed()` finishes it;
  * ``none``     — replacements only (OD1): marked agreed at once.

"Mark agreed" uses the same seam as `_request_agree()` without a route:
`_request_write('agreed')` (fires `request_agreed` once, hooks_p8) then
`_after_approval_transition('agreed')` (stamps `agreed_on`, the standard note,
the recruiter's mail when hiring emails are on), plus ONE timeline note that
names who chose what. `state` and `request_state` are never written directly
(R7).

GATES (R6). Every public method starts with `_gate()`; methods that take a
role also check the record as the user and that the role's company is one
the person is working in. No context key is ever a permission (RF1).
"""

import base64
import binascii
import logging
import math
from datetime import timedelta

from psycopg2 import IntegrityError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.tools import html2plaintext, is_html_empty, mute_logger
from odoo.tools.misc import format_date

from odoo.addons.biz_approval_workflow.models import definition as route_doc

from ..services.board_catalogue import BOARDS as CATALOGUE_BOARDS
from ..services.job_boards import BOARD_PROVIDERS
from .channels_p7 import CHANNEL_KINDS, ICONS as CHANNEL_ICONS, seed_text
from .forms_p2 import lang_word
from .hiring_common import (
    selection_labels,
    DOCREQ_TRIGGERS, GROUP_USER, INTERVIEW_MODES, P_DOCREQ_TRIGGER,
    P_INTERVIEW_DURATION, P_NOTIFY_MAIL, P_REFERRAL_ANNOUNCE, P_REFERRAL_AUTO,
    ROUND_KEYS, SENSITIVE_TYPES, advisory, as_id, counted, flag, fold, number,
    text)
from .joining_p6 import DEFAULT_PREJOIN
from .requests_p3 import SENT_STATES, _email_of

_logger = logging.getLogger(__name__)

SIGNOFF_PATHS = [
    ('ask', 'Ask the manager'),
    ('figures', 'I have the figures'),
    ('agreed', 'Already agreed'),
    ('none', 'No sign-off needed'),
]
#: OD1: "No sign-off needed" is allowed for these kinds of role only.
REPLACEMENT_TYPES = ('replacement', 'sensitive_replacement')

#: What the screen may write. Everything else in `vals` is ignored (test 6).
WHITELIST = (
    'title', 'department_id', 'country_id', 'pb_reach', 'pb_reach_country_ids', 'location', 'headcount',
    'role_type', 'scorecard_family', 'is_confidential', 'pb_role_level',
    'pb_staff_posting', 'budget_cost', 'currency_id', 'pb_target_close_date',
    'requirements', 'requested_by_id', 'recruiter_id', 'reporting_manager_id',
    'ask_message', 'remind_every_days', 'pb_signoff_path',
    'pb_outside_agreed_by_id', 'pb_outside_agreed_on',
    # OPENROLE P6 (§4): fields only the old nine-step form could change
    'remarks', 'target_start_date', 'recruiter_manager_id', 'pb_assignment',
)
M2O = {
    'department_id': 'hr.department', 'country_id': 'res.country',
    'currency_id': 'res.currency', 'requested_by_id': 'hr.employee',
    'recruiter_id': 'res.users', 'reporting_manager_id': 'hr.employee',
    'pb_outside_agreed_by_id': 'hr.employee',
    'recruiter_manager_id': 'res.users',
}
TEXT_LIMITS = {'title': 120, 'location': 120, 'pb_role_level': 200,
               'requirements': 6000, 'ask_message': 2000, 'remarks': 2000}
#: Date fields of the whitelist (typed and compared as dates).
DATE_KEYS = ('pb_target_close_date', 'pb_outside_agreed_on', 'target_start_date')
SELECTIONS = ('role_type', 'scorecard_family', 'pb_signoff_path',
              'pb_staff_posting')
#: The step that holds each field — a refusal lands there (GS-20).
FIELD_STEP = {
    'title': 'role', 'department_id': 'role', 'country_id': 'role',
    'pb_reach': 'role', 'pb_reach_country_ids': 'role',
    'location': 'role', 'headcount': 'role', 'role_type': 'role',
    'scorecard_family': 'role', 'is_confidential': 'role',
    'pb_role_level': 'role', 'pb_staff_posting': 'role',
    'budget_cost': 'signoff', 'currency_id': 'signoff',
    'pb_target_close_date': 'signoff', 'requirements': 'signoff',
    'ask_message': 'signoff', 'remind_every_days': 'signoff',
    'pb_signoff_path': 'signoff', 'pb_outside_agreed_by_id': 'signoff',
    'pb_outside_agreed_on': 'signoff',
    'requested_by_id': 'team', 'recruiter_id': 'team',
    'reporting_manager_id': 'team',
    # OPENROLE P6
    'remarks': 'role', 'target_start_date': 'role',
    'recruiter_manager_id': 'team', 'pb_assignment': 'interviews',
}
#: OPENROLE P6 (§3.2): on an open role step 2 keeps only the request's own
#: figures, and only while the request has not been sent in.
LIVE_SIGNOFF_FIELDS = ('budget_cost', 'currency_id', 'pb_target_close_date',
                       'requirements')
#: OPENROLE P6 (§4): the two files the old form held — the same limits as the
#: team head's request wizard (`journey._act_create`): a PDF or Word document
#: under 10 MB. kind -> (file field, name field, step).
FILE_KINDS = {
    'jd': ('pb_jd_file', 'pb_jd_filename', 'advert'),
    'assignment': ('pb_assignment_file', 'pb_assignment_filename', 'interviews'),
}
FILE_TYPES = ('.pdf', '.doc', '.docx')
FILE_MAX = 10 * 1024 * 1024
#: The first bytes of a PDF, an old Word file and a new one (a zip).
FILE_MAGIC = (b'%PDF', b'\xd0\xcf\x11\xe0', b'PK\x03\x04')
#: `_request_checklist()` keys → the step (and field) that answers them.
CHECKLIST_STEP = {
    'role': ('role', 'country_id'), 'why': ('role', 'role_type'),
    'headcount': ('role', 'headcount'), 'city': ('role', 'location'),
    'reports_to': ('team', 'reporting_manager_id'),
    'needs': ('signoff', 'requirements'), 'budget': ('signoff', 'budget_cost'),
    'close_by': ('signoff', 'pb_target_close_date'),
}
#: OPENROLE P3 — step 5. The lengths offered as one press; any whole number
#: of minutes from 15 to 240 is accepted (0 = the company's usual length).
LENGTHS = (30, 45, 60, 90)
MIN_MINUTES, MAX_MINUTES = 15, 240
FOCUS_LIMIT = 200
MAX_PANEL = 20
#: OPENROLE P4 — step 6. The two plain-text lines of the advert the studio
#: writes itself; the body is written in the advert's own form (a dialog).
ADVERT_LIMITS = {'title': 120, 'summary': 300}
#: Reading speed behind "about N minutes to read" (words per minute).
READ_WPM = 200
#: OPENROLE P5 — the nine steps, in DR1's order (the screen's rail is
#: `role_studio_words.roleSteps()`; the static test keeps the two equal).
STEPS = ('role', 'signoff', 'team', 'stages', 'interviews', 'advert', 'form',
         'places', 'check')
#: `cr.cache` key: role ids whose referrals `open()` keeps closed (P5).
QUIET_REFERRALS = 'pb_openrole_quiet_referrals'
#: The order ready places are listed in (handover §4.1).
PLACE_RANK = {'careers': 0, 'referral': 1, 'board': 2, 'social': 2, 'agency': 3}
#: How many names a row of "After the offer" lists.
AFTER_NAMES = 5
#: OPENROLE P6b — request mode (a team head's "Raise a hiring request"):
#: four steps, and the fields the old 4-step wizard sent (`journey._act_create`,
#: FACTS §13.4), each on the request-mode step that asks it. Nothing else a
#: team head sends is ever written (test 4).
REQUEST_STEPS = ('role', 'signoff', 'interviews', 'check')
REQUEST_FIELD_STEP = {
    'title': 'role', 'department_id': 'role', 'country_id': 'role',
    'pb_reach': 'role', 'pb_reach_country_ids': 'role',
    'role_type': 'role', 'headcount': 'role', 'location': 'role',
    'reporting_manager_id': 'role', 'pb_role_level': 'role',
    'requirements': 'role',
    'budget_cost': 'signoff', 'currency_id': 'signoff',
    'pb_target_close_date': 'signoff',
    'pb_assignment': 'interviews',
}
#: The discussions a request may name (the wizard's three).
REQUEST_ROUNDS = 3
#: A second "Send the request" for the same request inside this many seconds
#: (a double press) makes nothing new (test 10).
REQUEST_TWIN_SECONDS = 120

#: OPENROLE P8 (D3): the catalogue's boards that are FED from the careers page
#: (route `feed`: Careerjet, Jooble) or find it themselves (route `discovery`:
#: Google job search) — never posted by hand, so not "ready" by hand either.
NOT_BY_HAND = frozenset(b['key'] for b in CATALOGUE_BOARDS
                        if b['route'] in ('feed', 'discovery'))


class _NotSentIn(Exception):
    """OPENROLE P8 (D1): sending a just-made request in was refused. Raised
    inside the Send savepoint so nothing is kept; `message` is the product's
    own plain sentence, shown on Check and send."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class HiringRequisitionRoleStudio(models.Model):
    _inherit = 'pb.hiring.requisition'

    pb_signoff_path = fields.Selection(
        SIGNOFF_PATHS, string='Sign-off', copy=False,
        help='How the cost of this role is agreed, chosen in Open a role. '
             'Nothing happens until the role is opened.')
    pb_outside_agreed_by_id = fields.Many2one(
        'hr.employee', string='Agreed by', copy=False, ondelete='set null')
    pb_outside_agreed_on = fields.Date(string='Agreed on', copy=False)
    # OPENROLE P2: the template a studio-made role started from (step 4).
    # Empty for roles made by the other doors and for every role made before
    # P2 (no backfill).
    pb_stage_preset_id = fields.Many2one(
        'pb.hiring.stage.preset', string='Stage template', copy=False,
        ondelete='set null', index=True,
        help='The stage template this role started from in Open a role.')
    # OPENROLE P5: step 8 "Where it goes" — a PLAN kept on the draft and acted
    # on by `open()` only. Never read by the board or the publishing panel.
    pb_plan_channel_ids = fields.Many2many(
        'pb.hiring.channel', 'pb_hiring_role_plan_channel_rel',
        'requisition_id', 'channel_id', string='Places planned', copy=False,
        help='Where this role goes when it is opened from Open a role.')
    pb_plan_set = fields.Boolean(
        string='Places chosen', copy=False, default=False,
        help='On once the places were chosen in Open a role. Off: the usual '
             'places are used.')

    def _open_referrals(self):
        """OPENROLE P5 (addendum item 1): while `open()` of Open a role opens
        a role whose plan leaves referrals OUT, nothing here opens them — and
        so nobody is emailed about it. The guard is a set of role ids on the
        CURSOR (`cr.cache`), put there and taken away by `open()` itself;
        nothing a browser sends can set it (RF1). Every other door is
        unchanged."""
        held = self.env.cr.cache.get(QUIET_REFERRALS) or ()
        if len(self) == 1 and self.id in held:
            return bool(self.sudo().referral_open)
        return super()._open_referrals()

    def _pb_role_page_action(self):
        """OPENROLE P6 (§5.1): the role's own page on the Hiring board — the
        hub with the role in its context, as every deep link to a role does
        (FACTS §14 row 17). A client action, so no `views` (RC13)."""
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id(
            'pb_hiring.action_pb_hiring_hub')
        action['context'] = {'pb_role_id': self.id}
        return action

    def _pb_rounds(self):
        """OPENROLE P3: the role page's Rounds card also names the round's
        interviewers (read-only), when step 5 chose some."""
        rows = super()._pb_rounds()
        Step = self.env['pb.hiring.step'].sudo()
        for row in rows:
            step = Step.browse(row.get('step_id') or 0).exists()
            row['panel'] = ', '.join(step.pb_panel_employee_ids.mapped('name')) \
                if step else ''
        return rows


class HiringStepInterviewPlan(models.Model):
    """OPENROLE P3: what a round of a role is set to in Open a role, step 5.
    Empty on every existing row = today's behaviour (the schedule sheet's
    usual values). Read by `get_schedule_defaults`, never by `schedule()`."""
    _inherit = 'pb.hiring.step'

    pb_panel_employee_ids = fields.Many2many(
        'hr.employee', 'pb_hiring_step_panel_rel', 'step_id', 'employee_id',
        string='Interviewers', copy=False)
    pb_mode = fields.Selection(INTERVIEW_MODES, string='Format')
    pb_minutes = fields.Integer(string='Length (minutes)', default=0)


class PbHiringStagePresetRound(models.Model):
    """OPENROLE P3: a stage template's interview plan — format, length and
    scorecard for one round. Never people, never focus."""
    _name = 'pb.hiring.stage.preset.round'
    _description = 'Interview plan of a stage template'
    _order = 'preset_id, id'

    preset_id = fields.Many2one(
        'pb.hiring.stage.preset', string='Stage template', required=True,
        index=True, ondelete='cascade')
    stage_key = fields.Char(string='Round', required=True)
    mode = fields.Selection(INTERVIEW_MODES, string='Format')
    minutes = fields.Integer(string='Length (minutes)', default=0)
    scorecard_id = fields.Many2one(
        'pb.hiring.scorecard', string='Scorecard', ondelete='set null')
    company_id = fields.Many2one(
        'res.company', related='preset_id.company_id', store=True, index=True,
        readonly=True)

    @api.constrains('preset_id', 'stage_key')
    def _check_round(self):
        # Unique by (template, round) — checked here, not by SQL.
        for rec in self:
            if rec.stage_key not in ROUND_KEYS:
                raise ValidationError(_("That stage is not an interview round."))
            if self.sudo().search_count([('preset_id', '=', rec.preset_id.id),
                                         ('stage_key', '=', rec.stage_key),
                                         ('id', '!=', rec.id)]):
                raise ValidationError(_(
                    "This template already has a plan for that round."))


class HiringPresetInterviewPlan(models.Model):
    _inherit = 'pb.hiring.stage.preset'

    round_ids = fields.One2many(
        'pb.hiring.stage.preset.round', 'preset_id', string='Interview plan')


class PbHiringRoleStudioDoors(models.AbstractModel):
    """The role page learns whether a talent lead still has to confirm a
    sign-off recorded as "Already agreed" (the studio only opens roles that
    are being set up, so the confirmation needs a door on the role page)."""
    _inherit = 'pb.hiring'

    @api.model
    def get_requisition(self, requisition_id):
        row = super().get_requisition(requisition_id)
        # sudo: one flag about a role the caller has just been allowed to read.
        req = self.env['pb.hiring.requisition'].sudo().browse(
            as_id(requisition_id)).exists()
        row['pb_signoff_confirm'] = bool(
            req and self._can_write() and req.pb_signoff_path == 'agreed'
            and req.request_state == 'none' and req.state in ('setup', 'open'))
        return row

    @api.model
    def get_schedule_defaults(self, applicant_id, step_id=None, mode=None):
        """OPENROLE P3 (§4.2): with a step, ALSO the round's interviewers,
        format and length as step 5 set them — a key is left out when the
        step has no value, so the sheet keeps its usual one. Access is the
        same as before (the parent checks it first). Without a step the reply
        is exactly the old one."""
        res = super().get_schedule_defaults(applicant_id, step_id=step_id, mode=mode)
        if not as_id(step_id):
            return res
        # sudo: the caller passed the parent's recruit check for this
        # candidate's role; only that role's own step is read.
        app = self.env['hr.applicant'].sudo().browse(as_id(applicant_id)).exists()
        step = self.env['pb.hiring.step'].sudo().browse(as_id(step_id)).exists()
        req = app.pb_requisition_id if app else False
        if not (step and req and step.requisition_id == req):
            return res
        people = step.pb_panel_employee_ids.filtered(
            lambda e: e.active and e.company_id == req.company_id)
        if people:
            res['panel_employee_ids'] = people.ids
            res['panel_people'] = [
                {'id': e.id, 'name': e.name or '', 'role': e.job_title or '',
                 'fold': fold(e.name or '')} for e in people]
        if step.pb_mode:
            res['mode'] = step.pb_mode
        if step.pb_minutes:
            res['duration_minutes'] = step.pb_minutes
        return res


class PbHiringRoleStudio(models.AbstractModel):
    _name = 'pb.hiring.role.studio'
    _description = 'Open a role'

    # =====================================================================
    #  Gates and small helpers
    # =====================================================================
    def _hiring(self):
        return self.env['pb.hiring']

    def _gate(self):
        if not self._hiring()._can_recruit():
            raise AccessError(_(
                "Opening a role is for the hiring team. Ask your talent lead."))

    def _raise_gate(self):
        """OPENROLE P6b: who may raise a hiring request — the model's own
        rule (`_require_raise`: the hiring team, or whoever runs a part of
        the business), refused in its own plain words."""
        self.env['pb.hiring.requisition']._require_raise()

    def _gate_or_raise(self):
        """The hiring team, or a team head working on a request (the people
        search and the budget check serve both)."""
        if not self._hiring()._can_recruit():
            self._raise_gate()

    def _role(self, role_id, mode='read'):
        req = self.env['pb.hiring.requisition'].browse(as_id(role_id)).exists()
        if not req:
            raise MissingError(_("This role is no longer available."))
        req.check_access(mode)
        if req.company_id and req.company_id not in self.env.companies:
            raise AccessError(_(
                "This role belongs to a company you are not working in now."))
        if mode == 'write':
            self._hiring()._require_recruit(req)
        return req

    def _day(self, day):
        return format_date(self.env, day) if day else ''

    @staticmethod
    def _refusal(step, field, message):
        return {'ok': False, 'step': step, 'field': field, 'message': message}

    def _company_ids(self):
        return self.env.companies.ids or [self.env.company.id]

    def _recruiters(self):
        """Active internal members of the Recruiter group in my companies —
        the same list as `journey_options()['recruiters']`."""
        group = self.env.ref(GROUP_USER, raise_if_not_found=False)
        if not group:
            return []
        co = set(self._company_ids())
        # sudo: group membership is read to fill a picker, nothing else.
        users = group.sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and set(u.company_ids.ids) & co)
        return sorted([{'id': u.id, 'name': u.name or ''} for u in users],
                      key=lambda r: fold(r['name']))

    def _my_employee(self, company=None):
        Emp = self.env['hr.employee'].sudo()
        domain = [('user_id', '=', self.env.uid)]
        if company:
            hit = Emp.search(domain + [('company_id', '=', company.id)], limit=1)
            if hit:
                return hit
        return Emp.search(domain, limit=1)

    @staticmethod
    def _person(emp):
        # sudo by the caller: a name and whether an email exists, never more.
        if not emp:
            return False
        return {'id': emp.id, 'name': emp.name or '',
                'has_email': bool(_email_of(emp.user_id, emp))}

    def _rule(self, company, country):
        return self.env['pb.hiring.country.rule'].rule_for(
            company, country or company.country_id)

    @staticmethod
    def _lead_of(rule):
        if not rule:
            return False
        return rule.ta_lead_id or rule.recruiter_manager_id

    def _pause_sentence(self, company, dept, req=None):
        """'' unless hiring is paused for this team (pb_org_structure, when it
        is installed — it depends on this module, so it is probed)."""
        Model = self.env['pb.hiring.requisition']
        if not hasattr(Model, '_pb_pause_sentence'):
            return ''
        try:
            rec = req or Model.new({'department_id': dept.id if dept else False,
                                    'company_id': company.id})
            return rec._pb_pause_sentence() or ''
        except Exception:               # noqa: BLE001 — a hint, never a crash
            _logger.warning('pb_hiring: could not read the hiring pause',
                            exc_info=True)
            return ''

    def _labels(self, field):
        Model = self.env['pb.hiring.requisition']
        if field not in Model._fields:
            return []
        return [{'value': k, 'label': v} for k, v in
                Model._fields[field]._description_selection(self.env)]

    def _route_is_fast(self, company, req=None):
        """Does this company's route for hiring requests ask nobody ("No
        approval needed")? Then a request sent in is agreed at once."""
        try:
            process = self.env['biz.approval.process'].sudo()._by_key(
                'hiring_request')
            if not process:
                return False
            scopes = []
            if req:
                if not req._engine_managed():
                    return False
                scopes = [row['key'] for row in req.sudo()._chain_scopes()]
            _binding, version, _trace, error = self.env[
                'biz.approval.engine'].sudo()._resolve_binding(
                    company, process, scopes, 'any')
            if error or not version:
                return False
            steps = route_doc.decision_steps(version.definition)
            return bool(steps) and all(s['kind'] == 'fast' for s in steps)
        except Exception:               # noqa: BLE001 — a sentence, never a crash
            _logger.warning('pb_hiring: could not read the hiring route',
                            exc_info=True)
            return False

    # =====================================================================
    #  What the screen draws
    # =====================================================================
    def _preview_rates(self, company, pair=None):
        money = self.env['pb.hiring.money']
        rates = money._rates(company, currencies=pair)
        if pair and not all(cid in rates for cid in pair):
            return {}
        currencies = self.env['res.currency'].browse(pair or list(rates))
        return {c.id: dict(self._currency(c), rounding=c.rounding,
                           units=rates[c.id][0], date=str(rates[c.id][1] or ''),
                           date_label=money._rate_date(rates[c.id][1]))
                for c in currencies}

    def _money_options(self, company_ids, request_mode=False):
        money = self.env['pb.hiring.money']
        options = {}
        for company in self.env['res.company'].browse(company_ids):
            options[company.id] = {'base': money.hiring_currency(company).id}
            if not request_mode:
                options[company.id]['rates'] = self._preview_rates(company)
        return options

    def _options(self, request_mode=False):
        co = self._company_ids()
        Rule = self.env['pb.hiring.country.rule'].sudo()
        usual = set(Rule.search([('company_id', 'in', co),
                                 ('country_id', '!=', False)]).mapped('country_id').ids)
        for company in self.env['res.company'].sudo().browse(co):
            if company.country_id:
                usual.add(company.country_id.id)
        countries = self.env['res.country'].search_read(
            [], ['name', 'code', 'currency_id'], order='name')
        self.env['pb.hiring.requisition']._pb_rank_countries(countries)
        for country in countries:
            country['currency_id'] = country['currency_id'][0] if country['currency_id'] else False
        first = [dict(c, usual=True) for c in countries if c['id'] in usual]
        rest = [dict(c, usual=False) for c in countries if c['id'] not in usual]
        Model = self.env['pb.hiring.requisition']
        return {
            'departments': self._hiring()._departments(co),
            'money': self._money_options(co, request_mode=request_mode),
            'countries': first + rest,
            'role_types': self._labels('role_type'),
            'kinds': self._labels('scorecard_family'),
            'recruiters': self._recruiters(),
            'currencies': self.env['res.currency'].search_read(
                [('active', '=', True)], ['name', 'symbol']),
            'staff_posting': self._labels('pb_staff_posting')
            if 'pb_staff_posting' in Model._fields else False,
        }

    def _signoff_facts(self, company, req=None):
        """The one quiet line under the four choices (handover §4)."""
        Model = self.env['pb.hiring.requisition']
        rec = req or Model.new({'company_id': company.id})
        fast = self._route_is_fast(company, req)
        if fast:
            agree = _("In this company a request is agreed as soon as it is "
                      "sent in.")
        else:
            names = rec._agree_holders_names()
            approver = company.sudo().pb_mr_approver_id.name \
                if 'pb_mr_approver_id' in company._fields else ''
            agree = _("Agreed by: %(names)s, then %(approver)s",
                      names=names, approver=approver) if approver \
                else _("Agreed by: %s", names)
        offer = _("Offers do not wait for sign-off in this company.") \
            if advisory(self.env) else \
            _("An offer cannot be sent until this is agreed.")
        return {'agree': agree, 'offer': offer, 'fast': fast,
                'advisory': advisory(self.env)}

    def _team(self, company, dept, country):
        """Defaults the screen offers for an untouched field (saves nothing)."""
        manager = dept.sudo().manager_id if dept else self.env['hr.employee']
        rule = self._rule(company, country)
        lead = self._lead_of(rule)
        kind = False
        if dept:
            preset = self.env['pb.hiring.stage.preset']._match(
                company, dept, country or None)
            kind = preset.scorecard_family if preset else False
        recruiter = rule.recruiter_id if rule else self.env['res.users']
        return {
            'manager': self._person(manager),
            'recruiter': {'id': recruiter.id, 'name': recruiter.name or ''}
            if recruiter else False,
            'lead_name': lead.name if lead else '',
            'kind': kind or False,
            'paused': self._pause_sentence(company, dept) if dept else '',
            'country_name': (country or company.country_id).name or '',
        }

    def _me(self, company):
        emp = self._my_employee(company)
        return {'uid': self.env.uid, 'name': self.env.user.name or '',
                'employee': self._person(emp.sudo()) if emp else False,
                'company_id': self.env.company.id}

    @api.model
    def blank(self, mode=False):
        """A new role. OPENROLE P6b: a person who may raise a request but is
        not on the hiring team (a team head) gets REQUEST MODE whatever door
        they came by; the hiring team always gets the full screen (test 1),
        `mode='request'` from them is ignored."""
        if not self._hiring()._can_recruit() \
                and self.env['pb.hiring.requisition']._can_raise():
            return self._request_blank()
        self._gate()
        company = self.env.company
        options = self._options()
        currency = self.env['pb.hiring.money'].hiring_currency(company)
        Model = self.env['pb.hiring.requisition']
        me_recruits = any(r['id'] == self.env.uid for r in options['recruiters'])
        role = dict.fromkeys(WHITELIST, False)
        role.update({
            'id': False, 'name': '', 'title': '', 'location': '',
            'pb_reach': 'one', 'pb_reach_country_ids': [],
            'pb_role_level': '', 'requirements': '', 'ask_message': '',
            'headcount': 1, 'role_type': 'new_role', 'is_confidential': False,
            'budget_cost': 0.0, 'currency_id': currency.id,
            'remind_every_days': 2,
            'recruiter_id': self.env.uid if me_recruits else False,
            'state': 'setup', 'request_state': 'none',
        })
        if 'pb_staff_posting' in Model._fields:
            role['pb_staff_posting'] = 'outside'
        else:
            role.pop('pb_staff_posting')
        stages = self._stages_block(company=company)
        return {
            'ok': True, 'role': role, 'people': {}, 'options': options,
            'me': self._me(company), 'can_template': self._hiring()._can_write(),
            'signoff_facts': self._signoff_facts(company),
            'team': self._team(company, False, False),
            'stages': stages,
            'interviews': self._interviews_block(
                company=company,
                stage_ids=[row['id'] for row in stages['library'] if row['on']],
                preset=self.env['pb.hiring.stage.preset'].sudo().browse(
                    stages['usual_id'] or 0).exists()),
            # OPENROLE P4: the templates and the usual ones, for reading
            'advert': self._advert_block(company=company),
            'form': self._form_block(company=company),
            # OPENROLE P5: the usual places, for reading; the nine steps
            'places': self._places_block(company=company),
            'steps': list(STEPS),
            'checks': {'rows': [], 'next': [], 'can_open': False},
            'status': {'state': 'setup', 'request_state': 'none',
                       'request_label': ''},
            'stamp': False, 'today': str(fields.Date.context_today(self)),
            'currency': self._currency(currency),
        }

    @staticmethod
    def _currency(cur):
        return {'id': cur.id, 'symbol': cur.symbol or cur.name or '',
                'position': cur.position or 'after',
                'digits': cur.decimal_places, 'name': cur.name or ''}

    def _payload(self, req):
        rec = req.sudo()                # names of people and places only
        Model = self.env['pb.hiring.requisition']
        role = {
            'id': req.id, 'name': req.name or '', 'title': req.title or '',
            'department_id': req.department_id.id or False,
            'country_id': req.country_id.id or False,
            'pb_reach': req.pb_reach, 'pb_reach_country_ids': req.pb_reach_country_ids.ids,
            'location': req.location or '', 'headcount': req.headcount or 1,
            'role_type': req.role_type or 'new_role',
            'scorecard_family': req.scorecard_family or False,
            'is_confidential': bool(req.is_confidential),
            'pb_role_level': req.pb_role_level or '',
            'budget_cost': req.budget_cost or 0.0,
            'currency_id': req.currency_id.id or False,
            'pb_target_close_date': str(req.pb_target_close_date)
            if req.pb_target_close_date else False,
            'requirements': req.requirements or '',
            'requested_by_id': rec.requested_by_id.id or False,
            'recruiter_id': req.recruiter_id.id or False,
            'reporting_manager_id': rec.reporting_manager_id.id or False,
            'ask_message': req.ask_message or '',
            'remind_every_days': req.remind_every_days or 2,
            'pb_signoff_path': req.pb_signoff_path or False,
            'pb_outside_agreed_by_id': rec.pb_outside_agreed_by_id.id or False,
            'pb_outside_agreed_on': str(req.pb_outside_agreed_on)
            if req.pb_outside_agreed_on else False,
            'state': req.state, 'request_state': req.request_state,
            # OPENROLE P6 (§4)
            'remarks': req.remarks or '',
            'target_start_date': str(req.target_start_date)
            if req.target_start_date else False,
            'recruiter_manager_id': rec.recruiter_manager_id.id or False,
            'pb_assignment': bool(req.pb_assignment),
        }
        if 'pb_staff_posting' in Model._fields:
            role['pb_staff_posting'] = req.pb_staff_posting or 'outside'
        people = {key: self._person(rec[key]) for key in
                  ('requested_by_id', 'reporting_manager_id',
                   'pb_outside_agreed_by_id') if rec[key]}
        company = req.company_id or self.env.company
        mode = self._mode(req)
        return dict({
            'ok': True, 'role': role, 'people': people,
            'options': self._options(), 'me': self._me(company),
            'can_template': self._hiring()._can_write(),
            'signoff_facts': self._signoff_facts(company, req),
            'team': self._team(company, rec.department_id, rec.country_id),
            'stages': self._stages_block(req),
            'interviews': self._interviews_block(req),
            'advert': self._advert_block(req),          # OPENROLE P4
            'form': self._form_block(req),              # OPENROLE P4
            'places': self._places_block(req),          # OPENROLE P5
            'steps': list(STEPS),
            'checks': self._checks(req),
            'status': {'state': req.state, 'request_state': req.request_state,
                       'request_label': req._request_chip()[0]},
            'stamp': str(req.write_date),
            'today': str(fields.Date.context_today(self)),
            'currency': self._currency(req.currency_id or self.env['pb.hiring.money'].hiring_currency(company)),
        }, **self._edit_payload(req, mode))

    @api.model
    def load(self, role_id):
        """Any role the person may read: being set up, open, filled or
        closed (OPENROLE P6 §3.1). `mode` and each step's `lock` say what may
        change; every verb takes its gate from the same `_edit_rule`."""
        self._gate()
        req = self._role(role_id)
        return self._payload(req)

    # =====================================================================
    #  Edit mode (OPENROLE P6)
    #
    #  The studio opens any role. `_mode` names the three ways it is shown:
    #  `setup` (being set up — every P1–P5 rule as before), `live` (open
    #  for candidates — changes apply at once, §3.2) and `ended` (filled or
    #  closed — read-only). `_edit_rule(req, step)` is the ONE place that
    #  decides what this person may change on a step; `load()` hands the
    #  screen the same answers (`locks`), and `save()` and every step verb
    #  refuse exactly what it locks (test 3).
    # =====================================================================
    @staticmethod
    def _mode(req):
        if req.state == 'setup':
            return 'setup'
        if req.state == 'open':
            return 'live'
        return 'ended'

    def _may_recruit(self, req):
        """`_require_recruit(req)` as a yes/no (a cover answers only for the
        roles of the recruiter it stands in for)."""
        try:
            self._hiring()._require_recruit(req)
        except AccessError:
            return False
        return True

    @staticmethod
    def _request_sent(req):
        """The request has gone in (the manager's page is read-only then —
        `_page_save`'s own rule, `SENT_STATES` minus "not approved")."""
        return req.request_state in SENT_STATES \
            and req.request_state != 'not_approved'

    def _edit_rule(self, req, step, mode=None):
        """{'locked': bool, 'why': str, 'fields': {field: why}} — what this
        person may change on `step` of `req` (handover §3.2).

        OPENROLE P6b: `mode='request'` (no role yet — a team head's request
        is kept in the browser until it is sent) is the FOURTH mode of the
        same table: only the four request steps are open, and on them only
        the fields of `REQUEST_FIELD_STEP` (the old wizard's payload) — every
        other studio field of that step is locked for the team head."""
        out = {'locked': False, 'why': '', 'fields': {}}

        def lock(why):
            out.update(locked=True, why=why)
            return out

        mode = mode or self._mode(req)
        if mode == 'request':
            if step not in REQUEST_STEPS:
                return lock(_("The hiring team sets this up once your request "
                              "is in."))
            for key, at in FIELD_STEP.items():
                if REQUEST_FIELD_STEP.get(key, at) == step \
                        and key not in REQUEST_FIELD_STEP:
                    out['fields'][key] = _("The hiring team sets this.")
            return out
        if mode == 'ended':
            return lock(_("This role is filled") if req.state == 'filled'
                        else _("This role is closed"))
        if not self._may_recruit(req):
            return lock(_("Only the hiring team can change this role."))
        hiring = self._hiring()
        if step in ('stages', 'interviews', 'form'):
            if mode == 'live' and step == 'stages':
                if not hiring._can_write():
                    return lock(_("On an open role only the talent lead "
                                  "changes the stages."))
            elif not self._can_shape(req):
                return lock({
                    'stages': _("Its recruiter or the talent lead can change "
                                "the stages."),
                    'interviews': _("Its recruiter or the talent lead can "
                                    "change the interviews."),
                    'form': _("Its recruiter or the talent lead can change "
                              "the application form."),
                }[step])
            if step == 'form' and self._answered(req):
                return lock(_("People have already applied with this form, so "
                              "it stays as it is."))
            return out
        if mode != 'live':
            return out
        if step == 'role':
            if self._answered(req):
                out['fields']['department_id'] = _(
                    "It has candidates — the team cannot change now")
            if not hiring._can_write():
                out['fields']['scorecard_family'] = _(
                    "The talent lead can change the kind of role once it is "
                    "open.")
            out['fields']['is_confidential'] = _(
                "Change it on the role's page, under Details.")
        elif step == 'signoff':
            if self._request_sent(req):
                return lock(_("The request is agreed, so its figures stay as "
                              "they are.") if req.request_state == 'agreed'
                            else _("The request has been sent in, so its figures "
                                   "stay as they are."))
            for key in (k for k, st in FIELD_STEP.items()
                        if st == 'signoff' and k not in LIVE_SIGNOFF_FIELDS):
                out['fields'][key] = _(
                    "The role is open: its request is handled on the role's "
                    "page.")
        elif step == 'places':
            return lock(_("It is open already. Change where it goes from the "
                          "role's publishing."))
        return out

    def _after_live_write(self, req, changes):
        """What the model does around a change on an open role, and nothing
        more (§3.2): a new recruiter hears about the role through the usual
        notice (`_notify_recruiters`, told once — RF28; never about their
        own press), and the role's job follows through `_ensure_job` — the
        one existing sync (needs, recruiter, manager, how many). The job's
        NAME is not renamed: a job can be shared by several roles and
        `_ensure_job` never renames one (report §2)."""
        rec = req.sudo()
        if 'recruiter_id' in changes and rec.recruiter_id \
                and rec.recruiter_id.id != self.env.uid:
            req._leg('the recruiter notice', rec._notify_recruiters)
        if rec.job_id and set(changes) & {'requirements', 'recruiter_id',
                                          'reporting_manager_id', 'headcount'}:
            req._leg('the job of %s' % rec.name, rec._ensure_job)

    def _locked(self, req, step, field=''):
        """A refusal for `step` (and `field`) when `_edit_rule` locks it."""
        rule = self._edit_rule(req, step)
        why = rule['why'] if rule['locked'] else rule['fields'].get(field)
        if not why:
            return None
        return dict(self._refusal(step, field, why), locked=True)

    @staticmethod
    def _clean_draft(req):
        """A draft nobody was asked about and nobody applied to: its set-up
        can simply be cancelled (P1's "Cancel this set-up")."""
        return bool(req.state == 'setup' and req.request_state == 'none'
                    and not req.sudo().asked_on
                    and not req.sudo().applicant_ids)

    def _plan_name(self, req):
        """The approved plan a role came from (`pb_plan_hiring`, probed)."""
        if 'pb_plan_id' not in req._fields:
            return ''
        return req.sudo().pb_plan_id.display_name or ''

    def _files(self, req):
        rec = req.sudo()
        out = {}
        for kind, (field, name, _step) in FILE_KINDS.items():
            out[kind] = {'name': rec[name] or _("Attached file")} \
                if rec[field] else False
        return out

    def _request_card(self, req):
        """Step 2 on an open role: the request in plain words, who it waits
        on, the money facts, and whether its figures may still change."""
        rec = req.with_env(self.env).sudo()
        label, tone = req._request_chip()
        waits = ''          # "Waiting on X" is already the label while asked
        if req.request_state in ('sent_in', 'hr_ok'):
            waits = req._agree_holders_names() or ''
        cur = rec.currency_id
        rows = []
        for name, value in ((_("Expected yearly cost"), rec.budget_cost),
                            (_("Confirmed budget"), rec.budget_confirmed)):
            if value:
                pair = [name, req._money(value, cur)]
                line = self.env['pb.hiring.money']._line(
                    value, cur, rec.country_id.currency_id, rec.company_id)
                if line:
                    pair.append(line)
                rows.append(pair)
        if rec.budget_display_note:
            rows.append([_("Budget"), rec.budget_display_note])
        return {'label': label, 'tone': tone, 'waits': waits, 'rows': rows,
                'editable': not self._request_sent(req)}

    def _where_now(self, req):
        """Step 8 on an open (or ended) role: where it is now, from the
        publishing panel's own rows (`get_publish_panel`)."""
        hiring = self._hiring()
        if not self._may_recruit(req):
            return False
        panel = hiring._safe(lambda: hiring.get_publish_panel(req.id),
                             default=None)
        if not panel:
            return False
        return [{'name': row.get('name') or '', 'icon': row.get('icon') or 'link',
                 'kind': row.get('kind'), 'live': bool(row.get('live')),
                 'line': row.get('state_label') or ''}
                for row in panel.get('rows') or []]

    def _edit_payload(self, req, mode):
        out = {
            'mode': mode,
            'locks': {step: self._edit_rule(req, step) for step in STEPS},
            'files': self._files(req),
            'plan_name': self._plan_name(req),
            'can_close': bool(req.state in ('setup', 'open')
                              and self._hiring()._can_write()),
            'can_reopen': bool(req.state in ('filled', 'closed')
                               and self._hiring()._can_write()),
            'closing_note': req.sudo().closing_note or '',
            'can_discard': self._clean_draft(req),
        }
        if mode != 'setup':
            out['request_card'] = self._request_card(req)
            out['where_now'] = self._where_now(req)
        return out

    # --------------------------------------------------------- the files
    @api.model
    def file_save(self, role_id, kind, name, data):
        """Attach a job description (step 6) or an assignment brief (step 5):
        a PDF or Word document under 10 MB, checked here, not trusted from
        the browser."""
        self._gate()
        req = self._role(role_id, 'write')
        if kind not in FILE_KINDS:
            return self._refusal('role', '', _("That file cannot go there."))
        field, name_field, step = FILE_KINDS[kind]
        refused = self._locked(req, step, field)
        if refused:
            return refused
        name, content, refused = self._file_checked(step, field, name, data)
        if refused:
            return refused
        vals = {field: content, name_field: name}
        if kind == 'assignment':
            vals['pb_assignment'] = True
        req.with_context(lang='en_US').write(vals)
        return self._payload(req)

    def _file_checked(self, step, field, name, data):
        """(name, base64 bytes, refusal): a PDF or Word document under 10 MB,
        by its name AND its first bytes (P6; shared with request mode)."""
        name = str(name or '').strip()[:200]
        no = self._refusal(step, field, _(
            "Use a PDF or Word document smaller than 10 MB."))
        if not name.lower().endswith(FILE_TYPES):
            return name, None, no
        raw = data if isinstance(data, str) else ''
        if ',' in raw[:100] and raw[:5] == 'data:':
            raw = raw.split(',', 1)[1]
        if not raw or len(raw) > 14000000:
            return name, None, no
        try:
            content = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError):
            content = b''
        if not content or len(content) > FILE_MAX \
                or not content.startswith(FILE_MAGIC):
            return name, None, no
        return name, base64.b64encode(content), None

    @api.model
    def file_remove(self, role_id, kind):
        self._gate()
        req = self._role(role_id, 'write')
        if kind not in FILE_KINDS:
            return self._refusal('role', '', _("That file cannot go there."))
        field, name_field, step = FILE_KINDS[kind]
        refused = self._locked(req, step, field)
        if refused:
            return refused
        req.with_context(lang='en_US').write({field: False, name_field: False})
        return self._payload(req)

    # ------------------------------------------- close it / open it again
    @api.model
    def close(self, role_id, note):
        """Close a role being set up or open (§3.4) with a short reason —
        the model's `action_close(note)`. The talent lead's decision, as the
        board's own `close` verb (`_act_close` → `_require_write`)."""
        self._gate()
        req = self._role(role_id, 'write')
        self._hiring()._require_write()
        note = ' '.join(str(note or '').split())[:500]
        if not note:
            return self._refusal('check', 'closing_note', _(
                "Say in a few words why it is closed."))
        try:
            with self.env.cr.savepoint():
                req.action_close(note=note)
        except UserError as err:
            return self._refusal('check', '', str(err))
        return self._payload(req)

    @api.model
    def reopen(self, role_id):
        """Open a filled or closed role again — `action_reopen` (it goes back
        to being set up). The talent lead's decision, as closing it."""
        self._gate()
        req = self._role(role_id, 'write')
        self._hiring()._require_write()
        try:
            with self.env.cr.savepoint():
                req.action_reopen()
        except UserError as err:
            return self._refusal('check', '', str(err))
        return self._payload(req)

    @api.model
    def team_defaults(self, department_id, country_id=False):
        """What step 3 offers for a department and a country. Saves nothing."""
        self._gate()
        dept = self.env['hr.department'].sudo().browse(
            as_id(department_id)).exists()
        if dept and dept.company_id and dept.company_id not in self.env.companies:
            dept = self.env['hr.department']
        company = (dept.company_id if dept else False) or self.env.company
        country = self.env['res.country'].browse(as_id(country_id)).exists()
        return self._team(company, dept, country)

    @api.model
    def find_people(self, query='', limit=8, department_id=False):
        """Active employees of my companies by name, accent-blind (R78); the
        department's own people first. OPENROLE P6b: a team head picks who
        the person reports to and who interviews from the same list (the old
        request wizard sent them every employee's name)."""
        self._gate_or_raise()
        # sudo: a name search across my companies' staff, the boundary in the
        # domain (R89); only names, jobs and departments leave this method.
        rows = self.env['hr.employee'].sudo().search_read(
            [('company_id', 'in', self._company_ids()), ('active', '=', True)],
            ['id', 'name', 'job_title', 'department_id', 'work_email',
             'user_id'], limit=5000)
        q = fold(query or '').strip()
        dep = as_id(department_id)
        out = []
        for r in rows:
            if q and q not in fold(r['name'] or ''):
                continue
            out.append({
                'id': r['id'], 'name': r['name'] or '',
                'job': r.get('job_title') or '',
                'department': r['department_id'][1] if r.get('department_id') else '',
                'has_email': bool(r.get('work_email') or r.get('user_id')),
                'mine': bool(dep and r.get('department_id')
                             and r['department_id'][0] == dep),
            })
        out.sort(key=lambda r: (not r['mine'], fold(r['name'])))
        return out[:max(1, min(int(limit or 8), 30))]

    # =====================================================================
    #  The budget check (side card 2 on step 2) — saves nothing
    # =====================================================================
    @api.model
    def budget_check(self, vals):
        """The product's own sums (`_read_budget`) on an unsaved record
        (GS-15). Nothing is written. OPENROLE P6b: a team head sees the same
        verdict, the cost and who is told — never what is left in the
        department's budget (the manager's own request page does not show it
        either), and never for a saved role."""
        hiring_team = self._hiring()._can_recruit()
        self._gate_or_raise()
        vals = vals if isinstance(vals, dict) else {}
        if not hiring_team:
            vals = dict(vals, id=False)
        Model = self.env['pb.hiring.requisition']
        dept = self.env['hr.department'].sudo().browse(
            as_id(vals.get('department_id'))).exists()
        if dept and dept.company_id and dept.company_id not in self.env.companies:
            dept = self.env['hr.department']
        company = (dept.company_id if dept else False) or self.env.company
        currency = self.env['res.currency'].browse(
            as_id(vals.get('currency_id'))).exists() or self.env['pb.hiring.money'].hiring_currency(company)
        try:
            cost = float(vals.get('budget_cost') or 0.0)
        except (TypeError, ValueError):
            cost = 0.0
        if not math.isfinite(cost) or cost < 0:
            cost = 0.0
        confirmed = 0.0
        if vals.get('id'):
            saved = self._role(vals['id'])
            confirmed = saved.budget_confirmed or 0.0
        values = {
            'department_id': dept.id if dept else False,
            'company_id': company.id, 'currency_id': currency.id,
            'budget_cost': cost, 'budget_confirmed': confirmed,
            'country_id': as_id(vals.get('country_id')) or False,
            'requested_by_id': as_id(vals.get('requested_by_id')) or False,
            'title': vals.get('title') or '',
        }
        rec = Model.new(values)
        status, remaining, budget_cur, note = rec._read_budget(for_display=True)
        budget_cur = budget_cur or currency
        over = 0.0
        # The bar and the overrun share the department currency. With no
        # comparison, keep the original amount and its own label together.
        if status == 'unknown':
            budget_cur = currency
        else:
            cost = rec._budget_quote(budget_cur)['amount']
            if status == 'over':
                over = budget_cur.round(cost - remaining)
        try:
            told = rec._budget_people().mapped('name')
        except Exception:               # noqa: BLE001 — names, never a crash
            _logger.warning('pb_hiring: could not list the budget people',
                            exc_info=True)
            told = []
        result = {
            'status': status, 'remaining': remaining if hiring_team else None,
            'over_by': over,
            # the product's note names what is left — not for a team head
            'cost': cost,
            'note': (note or '') if hiring_team or status == 'unknown' else '',
            'told': sorted(set(told)),
            'currency': self._currency(budget_cur),
            'department': dept.name if dept else '',
        }
        if not hiring_team and currency.active and values['country_id']:
            # The existing preview supplies just the two sides of the writer's
            # estimate, even before typing starts. No full company rate table.
            local = self.env['res.country'].browse(values['country_id']).exists().currency_id
            if local and local != currency:
                pair = self._preview_rates(company, [currency.id, local.id])
                if pair:
                    result.update(company_id=company.id, rates=pair)
        return result

    # =====================================================================
    #  Saving a step
    # =====================================================================
    def _clean(self, vals, req=None):
        """(values, refusal): the whitelist, typed and checked at the door."""
        Model = self.env['pb.hiring.requisition']
        recruiters = None
        out = {}
        if 'pb_reach' in vals or 'pb_reach_country_ids' in vals:
            try:
                out.update(Model._pb_reach_values(
                    vals.get('pb_reach', req.pb_reach if req else 'one'),
                    vals.get('pb_reach_country_ids', req.pb_reach_country_ids.ids if req else [])))
            except ValidationError as exc:
                return None, self._refusal('role', 'pb_reach_country_ids', str(exc))
        for key in WHITELIST:
            if key in out:
                continue
            if key not in vals or key not in Model._fields:
                continue
            value = vals[key]
            step = FIELD_STEP[key]
            if key in M2O:
                rid = as_id(value)
                if not rid:
                    out[key] = False
                    continue
                rec = self.env[M2O[key]].sudo().browse(rid).exists()
                if not rec:
                    return None, self._refusal(step, key, _(
                        "That choice is no longer available. Pick another."))
                if key == 'department_id' and rec.company_id \
                        and rec.company_id not in self.env.companies:
                    return None, self._refusal(step, key, _(
                        "Choose a department of a company you work in."))
                if M2O[key] == 'hr.employee' and rec.company_id \
                        and rec.company_id not in self.env.companies:
                    return None, self._refusal(step, key, _(
                        "Choose someone who works in one of your companies."))
                if key == 'recruiter_id':
                    if recruiters is None:
                        recruiters = {r['id'] for r in self._recruiters()}
                    if rec.id not in recruiters:
                        return None, self._refusal(step, key, _(
                            "Choose a recruiter from the hiring team."))
                if key == 'recruiter_manager_id' and (
                        rec.share or not rec.active
                        or not set(rec.company_ids.ids) & set(self._company_ids())):
                    return None, self._refusal(step, key, _(
                        "Choose someone who works in one of your companies."))
                if key == 'currency_id' and not rec.active:
                    return None, self._refusal(step, key, _(
                        "That currency is not in use. Pick another."))
                out[key] = rec.id
            elif key == 'headcount':
                try:
                    number = int(value)
                except (TypeError, ValueError, OverflowError):
                    number = 0
                if number < 1 or number > 500:
                    return None, self._refusal(step, key, _(
                        "Type how many people, from 1 to 500."))
                out[key] = number
            elif key == 'budget_cost':
                try:
                    number = float(value or 0.0)
                    valid = math.isfinite(number) and number >= 0
                except (TypeError, ValueError, OverflowError):
                    valid = False
                if not valid:
                    return None, self._refusal(step, key, _(
                        "Type the yearly cost as a number, 0 or more."))
                out[key] = number
            elif key == 'remind_every_days':
                try:
                    out[key] = max(1, min(int(value or 2), 10))
                except (TypeError, ValueError, OverflowError):
                    out[key] = 2
            elif key in DATE_KEYS:
                if not value:
                    out[key] = False
                    continue
                try:
                    out[key] = fields.Date.to_date(value)
                except (TypeError, ValueError):
                    return None, self._refusal(step, key, _("Pick a date."))
            elif key in ('is_confidential', 'pb_assignment'):
                out[key] = bool(value)
            elif key in SELECTIONS:
                allowed = dict(Model._fields[key]._description_selection(self.env))
                if not value:
                    out[key] = False
                elif value in allowed:
                    out[key] = value
                else:
                    return None, self._refusal(step, key, _(
                        "That choice is not one of the options."))
            else:
                text = str(value or '').strip()
                out[key] = text[:TEXT_LIMITS.get(key, 2000)] or False
        if out.get('pb_outside_agreed_on') and \
                out['pb_outside_agreed_on'] > fields.Date.context_today(self):
            return None, self._refusal('signoff', 'pb_outside_agreed_on', _(
                "The day it was agreed cannot be in the future."))
        return out, None

    def _none_refused(self, path, role_type):
        if path == 'none' and role_type not in REPLACEMENT_TYPES:
            return self._refusal('signoff', 'pb_signoff_path', _(
                "No sign-off is only for replacements. A new seat needs "
                "sign-off."))
        return None

    @staticmethod
    def _differs(req, key, value):
        current = req[key]
        if key == 'pb_reach_country_ids':
            return set(current.ids) != set(value[0][2])
        if key in M2O:
            return (current.id or False) != (value or False)
        if key in DATE_KEYS:
            return (current or False) != (value or False)
        if key == 'budget_cost':
            return abs((current or 0.0) - (value or 0.0)) > 1e-9
        if key in ('headcount', 'remind_every_days', 'is_confidential',
                   'pb_assignment'):
            return bool(current) != bool(value) if key in (
                'is_confidential', 'pb_assignment') else current != value
        return (current or False) != (value or False)

    def _error(self, error):
        """A model refusal, re-worded on the step that caused it (GS-20).
        Model writes run in English so their messages can be matched."""
        message = str(error)
        if 'country of the offer sent for sign-off' in message:
            return self._refusal('role', 'pb_reach', _(
                "Keep the country of the offer sent for sign-off."))
        if 'country of the offer' in message:
            return self._refusal('role', 'pb_reach', _(
                "Keep the country of the offer that has already gone out."))
        if 'at least one person' in message:
            return self._refusal('role', 'headcount', _(
                "Type how many people, from 1 to 500."))
        if 'paused' in message.lower():
            return self._refusal('role', 'department_id', _(
                "Hiring is paused for this team, so a new role cannot be "
                "opened here."))
        _logger.info('pb_hiring: Open a role could not save: %s', message)
        return self._refusal('role', '', _(
            "That could not be saved. Check your answers and try again."))

    @api.model
    def save(self, role_id, vals):
        """`role_id` False creates the draft role; else writes it while it is
        being set up. Returns `load()` or a refusal on a step key."""
        self._gate()
        if not isinstance(vals, dict):
            return self._refusal('role', '', _(
                "That could not be saved. Check your answers and try again."))
        Model = self.env['pb.hiring.requisition']
        req = self._role(role_id, 'write') if role_id else Model
        out, refused = self._clean(vals, req)
        if refused:
            return refused
        if req:
            if req.pb_reach == 'one' and out.get('pb_reach', 'one') == 'one':
                # Keep the original studio lock, with a plain message if the row is busy.
                if not req.try_lock_for_update():
                    return self._refusal('role', '', req._pb_busy_words())
            else:
                try:
                    req._pb_lock_reach()
                except UserError as exc:
                    return self._refusal('role', 'pb_reach', str(exc))
            live = self._mode(req) != 'setup'
            # OPENROLE P6 (§3.1): every changed field passes its step's rule
            # (`_edit_rule`) — the same answer the screen drew its locks from.
            rules = {}
            for key in sorted(out, key=lambda k: STEPS.index(FIELD_STEP[k])):
                if not self._differs(req, key, out[key]):
                    continue
                step = FIELD_STEP[key]
                if step not in rules:
                    rules[step] = self._edit_rule(req, step)
                rule = rules[step]
                why = rule['why'] if rule['locked'] else rule['fields'].get(key)
                if why:
                    return dict(self._refusal(step, key, why), locked=True)
            for key in ('role_type', 'currency_id', 'pb_staff_posting'):
                if key in out and not out[key]:
                    out.pop(key)        # required on the model: keep the saved one
            if 'title' in out and not out['title']:
                return self._refusal('role', 'title', _("Give the role a name."))
            if 'department_id' in out:
                if not out['department_id']:
                    return self._refusal('role', 'department_id',
                                         _("Choose the department."))
                dept = self.env['hr.department'].sudo().browse(out['department_id'])
                if (dept.company_id or req.company_id) != req.company_id:
                    return self._refusal('role', 'department_id', _(
                        "Choose a department of %s.", req.company_id.name))
            if not live:
                refused = self._none_refused(
                    out.get('pb_signoff_path', req.pb_signoff_path),
                    out.get('role_type', req.role_type))
                if refused:
                    return refused
            changes = {k: v for k, v in out.items() if self._differs(req, k, v)}
            # OPENROLE P2 (§4.4): a new kind (or department, or country) on a
            # draft whose stages were never changed for it re-applies the
            # usual template; changed stages are kept (step 4 says so).
            # Never on an open role (P6): its stages are the talent lead's.
            follow = not live and bool(set(changes) & {
                'scorecard_family', 'department_id', 'country_id'}) \
                and not self._stages_changed(req)
            try:
                with self.env.cr.savepoint():
                    if changes:
                        req.with_context(lang='en_US').write(changes)
                    if live and changes:
                        self._after_live_write(req, changes)
                    if follow:
                        usual = self._role_usual(req)
                        wanted = self._optional_of(usual)
                        mine = set(self._optional(
                            req.sudo().pb_visible_stage_ids).ids)
                        before = req.sudo().pb_stage_preset_id
                        if (usual != before or wanted != mine) and \
                                not self._busy_refusal(req, mine - wanted):
                            self._write_stages(req, wanted, usual)
                            # OPENROLE P3 (§4.4): a new template brings its
                            # interview plan (never people, never focus).
                            if usual != before:
                                self._apply_plan(req, usual)
            except AccessError:
                raise
            except (UserError, ValidationError, IntegrityError, ValueError,
                    TypeError) as err:
                return self._error(err)
            return self._payload(req)

        # ---------------------------------------------------- the first save
        title = (out.get('title') or '').strip()
        if not title:
            return self._refusal('role', 'title', _("Give the role a name."))
        if not out.get('department_id'):
            return self._refusal('role', 'department_id',
                                 _("Choose the department."))
        dept = self.env['hr.department'].sudo().browse(out['department_id'])
        company = dept.company_id or self.env.company
        if company not in self.env.companies:
            return self._refusal('role', 'department_id', _(
                "Choose a department of a company you work in."))
        paused = self._pause_sentence(company, dept)
        if paused:
            return self._refusal('role', 'department_id', paused)
        out['role_type'] = out.get('role_type') or 'new_role'
        refused = self._none_refused(out.get('pb_signoff_path'), out['role_type'])
        if refused:
            return refused
        country = self.env['res.country'].browse(out.get('country_id') or 0).exists()
        out['company_id'] = company.id
        if not out.get('currency_id'):
            out['currency_id'] = self.env['pb.hiring.money'].hiring_currency(company).id
        if not out.get('recruiter_id'):
            # DR2: passing a recruiter keeps the country-rule notice quiet
            # until the role is opened (FACTS §1.3 row 4).
            rule = self._rule(company, country)
            recruiter = rule.recruiter_id if rule else self.env['res.users']
            out['recruiter_id'] = recruiter.id if recruiter and recruiter.active \
                else self.env.uid
        if not out.get('requested_by_id'):
            manager = dept.manager_id
            out['requested_by_id'] = manager.id if manager \
                else self._my_employee(company).id or False
        if not out.get('reporting_manager_id'):
            out['reporting_manager_id'] = out['requested_by_id'] or False
        for key in ('scorecard_family', 'pb_staff_posting'):
            if not out.get(key):
                out.pop(key, None)      # the model's own default decides
        # OPENROLE P2 (§4.4 + addendum 2): the template is worked out FIRST
        # and its stages passed in, which skips the model's own matching.
        preset = self._usual_preset(company, dept, country,
                                    out.get('scorecard_family'))
        out['pb_visible_stage_ids'] = [(6, 0, self._start_ids(preset))]
        out['pb_stage_preset_id'] = preset.id or False
        if not out.get('scorecard_family') and preset.scorecard_family:
            out['scorecard_family'] = preset.scorecard_family
        try:
            with self.env.cr.savepoint():
                req = Model.with_context(lang='en_US').create(out)
                self._apply_plan(req, preset)       # OPENROLE P3 §4.4
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError, ValueError,
                TypeError) as err:
            return self._error(err)
        return self._payload(req.with_context(lang=self.env.lang))

    # =====================================================================
    #  Step 4 — the stages (OPENROLE P2)
    #
    #  A role keeps a SET of the company's stages (DR5): order and names stay
    #  company-wide. Per role a person removes an optional stage or adds one
    #  back; a template (`pb.hiring.stage.preset`) is where a role starts.
    #  "Optional" = a working stage (open family) that is not always on.
    # =====================================================================
    def _stage_rows(self):
        """Every working stage in board order (the global sequence)."""
        return self.env['hr.recruitment.stage'].sudo().search(
            [('pb_key', '!=', False), ('pb_family', '=', 'open')],
            order='sequence,id')

    @staticmethod
    def _optional(stages):
        return stages.filtered(lambda s: s.pb_key and s.pb_family == 'open'
                               and not s.pb_always_on)

    def _start_ids(self, preset):
        """The stages a template gives a new role — the same fallbacks as
        `_pb_default_stage_ids` (an empty template gives Standard's stages,
        then every working stage). Never empty."""
        ids = preset.sudo().stage_ids.ids if preset else []
        if not ids:
            ids = self.env['pb.hiring.stage.preset']._standard_stages().ids
        if not ids:
            ids = self._stage_rows().ids
        return ids

    def _optional_of(self, preset):
        Stage = self.env['hr.recruitment.stage'].sudo()
        return set(self._optional(Stage.browse(self._start_ids(preset))).ids)

    def _usual_preset(self, company, dept=None, country=None, kind=None):
        """The template a studio-made role starts with (handover §4.4 as
        changed by the addendum, item 2): (1) the country rule's Stage set —
        a tenant's own country set-up is never overridden by a starter;
        (2) a named template of the chosen kind (lowest sequence, then id);
        (3) department + country → department → country → Standard."""
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        rec = self.env['pb.hiring.requisition'].new({
            'company_id': company.id,
            'department_id': dept.id if dept else False,
            'country_id': country.id if country else False})
        preset = rec._pb_country_preset()
        if preset:
            return preset
        if kind:
            named = Preset.search(Preset._named_domain(company)
                                  + [('scorecard_family', '=', kind)],
                                  order='sequence,id', limit=1)
            if named:
                return named
        return rec._pb_default_preset()

    def _role_usual(self, req):
        rec = req.sudo()
        return self._usual_preset(rec.company_id, rec.department_id,
                                  rec.country_id, rec.scorecard_family)

    def _role_base(self, req, usual=None):
        """The template the role is measured against: the one it started
        from, else (roles made before P2) the usual one."""
        return req.sudo().pb_stage_preset_id or usual or self._role_usual(req)

    def _stages_changed(self, req, usual=None):
        rec = req.sudo()
        mine = set(self._optional(rec.pb_visible_stage_ids).ids)
        return mine != self._optional_of(self._role_base(req, usual))

    def _busy(self, req):
        """{stage id: candidates of THIS role sitting there}."""
        if not req:
            return {}
        # sudo: a count per stage for a role the caller may read; no names.
        groups = self.env['hr.applicant'].sudo()._read_group(
            [('pb_requisition_id', '=', req.id)], ['stage_id'], ['__count'])
        return {stage.id: count for stage, count in groups if stage}

    def _busy_refusal(self, req, removing):
        busy = self._busy(req)
        Stage = self.env['hr.recruitment.stage'].sudo()
        for stage in Stage.browse(sorted(removing)).sorted('sequence'):
            count = busy.get(stage.id) or 0
            if count == 1:
                return self._refusal('stages', 'stages', _(
                    "Move the person in %s first.", stage.name))
            if count:
                return self._refusal('stages', 'stages', _(
                    "Move the %(n)s people in %(stage)s first.", n=count,
                    stage=stage.name))
        return None

    def _can_shape(self, req):
        """OD4: the talent lead, the role's own recruiter, or somebody
        standing in for that recruiter may shape THIS role's stages."""
        hiring = self._hiring()
        if hiring._can_write():
            return True
        recruiter = req.sudo().recruiter_id
        if not recruiter:
            return False
        return recruiter.id == self.env.uid or \
            recruiter.id in (hiring._covered_uids() or [])

    def _kinds(self):
        return {row['value']: row['label']
                for row in self._labels('scorecard_family')}

    def _stages_block(self, req=None, company=None, dept=None, country=None,
                      kind=None):
        """What step 4 and the journey card draw (handover §4.3)."""
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        Stage = self.env['hr.recruitment.stage'].sudo()
        rec = req.sudo() if req else None
        if rec:
            company, dept = rec.company_id, rec.department_id
            country, kind = rec.country_id, rec.scorecard_family
        company = company or self.env.company
        usual = self._usual_preset(company, dept, country, kind)
        base = self._role_base(req, usual) if rec else usual
        stages = self._stage_rows()
        always = stages.filtered('pb_always_on')
        if rec:
            mine = set(self._optional(rec.pb_visible_stage_ids).ids)
        else:
            mine = self._optional_of(usual)
        changed = bool(rec) and mine != self._optional_of(base)
        kinds = self._kinds()

        listed = list(Preset.search(Preset._named_domain(company),
                                    order='sequence,id'))
        for extra in (base, usual):
            if extra and extra not in listed and not extra.is_standard:
                listed.append(extra)
        standard = Preset.search([('company_id', '=', company.id),
                                  ('is_standard', '=', True)], limit=1)
        if standard and standard not in listed:
            listed.append(standard)
        templates = []
        for preset in listed:
            templates.append({
                'id': preset.id, 'name': preset.name or '',
                'kind': preset.scorecard_family or False,
                'kind_label': kinds.get(preset.scorecard_family, ''),
                'count': len(always) + len(self._optional_of(preset)),
                'stage_ids': sorted(self._optional_of(preset)),
                'usual': preset == usual,
                'scope': 'standard' if preset.is_standard
                else ('named' if preset._is_named() else 'matched'),
            })
        # Typical days per stage — the board's own sums (`_avg_days`): this
        # role's history once it has some, else the company's (a role being
        # set up has none). Never a made-up number (GS-15).
        hiring = self._hiring()
        days = (hiring._avg_days(rec, []) if rec and rec.job_id else {}) or \
            hiring._avg_days(False, [], domain=[('company_id', '=', company.id)],
                             limit=20000) or {}
        busy = self._busy(req) if rec else {}
        library = [{
            'id': st.id, 'key': st.pb_key, 'name': st.name or '',
            'meaning': st.pb_meaning or '',
            'always_on': bool(st.pb_always_on),
            'optional': not st.pb_always_on,
            'on': bool(st.pb_always_on) or st.id in mine,
            'days': days.get(st.id) or False,
            'busy': busy.get(st.id, 0),
        } for st in stages]
        return {
            'templates': templates, 'library': library,
            'preset_id': base.id or False, 'preset_name': base.name or '',
            'usual_id': usual.id or False, 'usual_name': usual.name or '',
            'changed': changed,
            'kind_moved': bool(changed and usual and usual != base),
            'count': len(always) + len(mine),
            'can_shape': self._can_shape(req) if rec else True,
            'can_template': bool(self._hiring()._can_write()),
            'offer_id': (Stage._pb_stage('offer').id or False),
        }

    def _write_stages(self, req, optional_ids, preset):
        """The role's set = the chosen optional stages + every always-on
        working stage; and the template it now follows."""
        always = self._stage_rows().filtered('pb_always_on')
        req.with_context(lang='en_US').write({
            'pb_visible_stage_ids': [(6, 0, sorted(set(optional_ids))
                                      + always.ids)],
            'pb_stage_preset_id': preset.id if preset else False,
        })

    def _shape_gate(self, role_id, step='stages'):
        """(role, refusal) for the shaping verbs of steps 4, 5 and 7. On a
        role being set up nothing changed (P2–P4: AccessError for somebody
        who may not shape it); on an open or ended role the step's rule
        (`_edit_rule`, OPENROLE P6) answers with a refusal."""
        req = self._role(role_id, 'write')
        if self._mode(req) != 'setup':
            return req, self._locked(req, step)
        if not self._can_shape(req):
            if step == 'interviews':
                raise AccessError(_(
                    "Its recruiter or the talent lead can change the interviews."))
            if step == 'form':
                raise AccessError(_(
                    "Its recruiter or the talent lead can change the application "
                    "form."))
            raise AccessError(_(
                "Its recruiter or the talent lead can change the stages."))
        return req, None

    def _shaped(self, req, extra=None):
        out = {'ok': True, 'stages': self._stages_block(req),
               'interviews': self._interviews_block(req),
               'checks': self._checks(req)}
        out.update(extra or {})
        return out

    def _try_write_stages(self, req, wanted, preset, plan=False):
        current = set(self._optional(req.sudo().pb_visible_stage_ids).ids)
        refused = self._busy_refusal(req, current - wanted)
        if refused:
            return refused
        req.lock_for_update()
        try:
            with self.env.cr.savepoint():
                self._write_stages(req, wanted, preset)
                if plan:
                    self._apply_plan(req, preset)   # OPENROLE P3 §4.4
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError, ValueError,
                TypeError) as err:
            _logger.info('pb_hiring: stages not saved: %s', err)
            return self._refusal('stages', 'stages', _(
                "That could not be saved. Check your answers and try again."))
        return None

    @api.model
    def stage_plan(self, vals):
        """The template a kind + department + country would give, with its
        stages. Saves nothing (test 16)."""
        self._gate()
        vals = vals if isinstance(vals, dict) else {}
        dept = self.env['hr.department'].sudo().browse(
            as_id(vals.get('department_id'))).exists()
        if dept and dept.company_id and dept.company_id not in self.env.companies:
            dept = self.env['hr.department']
        company = (dept.company_id if dept else False) or self.env.company
        country = self.env['res.country'].browse(
            as_id(vals.get('country_id'))).exists()
        kind = vals.get('scorecard_family') or False
        if kind not in self._kinds():
            kind = False
        return self._stages_block(company=company, dept=dept, country=country,
                                  kind=kind)

    @api.model
    def stages_save(self, role_id, stage_ids, preset_id=False):
        """Step 4: this role's optional stages (always-on ones are implied)
        and, when a template tile was picked, that template."""
        self._gate()
        req, refused = self._shape_gate(role_id)
        if refused:
            return refused
        Stage = self.env['hr.recruitment.stage'].sudo()
        preset = self._role_base(req)
        followed = req.sudo().pb_stage_preset_id
        if self._mode(req) != 'setup':
            # OPENROLE P6 (§3.2): an open role removes or adds back stages;
            # it does not move to another template (the tiles are hidden).
            preset_id = False
        if preset_id:
            pick = self.env['pb.hiring.stage.preset'].sudo().browse(
                as_id(preset_id)).exists()
            if not pick or not pick.active or pick.company_id != req.company_id:
                return self._refusal('stages', 'stages', _(
                    "That template is no longer there. Pick another."))
            preset = pick
        ids = [as_id(i) for i in (stage_ids or []) if as_id(i)]
        wanted = set(self._optional(Stage.browse(ids).exists()).ids)
        if not wanted:
            return self._refusal('stages', 'stages', _(
                "Keep at least one stage between the shortlist and the offer."))
        # OPENROLE P3 (§4.4): picking ANOTHER template (a tile, or the
        # kind-changed Reset) brings its interview plan; removing or adding
        # a stage under the same template does not.
        refused = self._try_write_stages(
            req, wanted, preset, plan=bool(preset_id) and preset != followed)
        return refused or self._shaped(req)

    @api.model
    def stages_reset(self, role_id):
        """Back to the template's own stages (the one the role started from,
        else the usual one)."""
        self._gate()
        req, refused = self._shape_gate(role_id)
        if refused:
            return refused
        preset = self._role_base(req)
        refused = self._try_write_stages(req, self._optional_of(preset), preset)
        return refused or self._shaped(req)

    @api.model
    def template_from_role(self, role_id, name, kind=False):
        """The talent lead keeps this role's stages as a new named template
        (OD4) — and the role now follows it."""
        self._gate()
        if not self._hiring()._can_write():
            raise AccessError(_("Making a template is for the talent lead."))
        req = self._role(role_id, 'write')
        if req.state != 'setup':
            # OPENROLE P6: templates are made from a role being set up
            return dict(self._refusal('stages', '', _(
                "Make a template from a role that is being set up.")),
                locked=True)
        Preset = self.env['pb.hiring.stage.preset']
        name = str(name or '').strip()
        if not name:
            return self._refusal('stages', 'template_name', _(
                "Give the template a name."))
        if len(name) > 60:
            return self._refusal('stages', 'template_name', _(
                "Keep a template name under 60 characters."))
        company = req.company_id
        if Preset._named_name_taken(company, name):
            return self._refusal('stages', 'template_name', _(
                "There is already a template called %s. Pick another name.",
                name))
        kind = kind or False
        if kind and kind not in self._kinds():
            return self._refusal('stages', 'template_kind', _(
                "That kind of role is not one of the options."))
        mine = self._optional(req.sudo().pb_visible_stage_ids)
        if not mine:
            return self._refusal('stages', 'stages', _(
                "Keep at least one stage between the shortlist and the offer."))
        seq = max(Preset.sudo().search(Preset._named_domain(company))
                  .mapped('sequence') or [0]) + 10
        try:
            with self.env.cr.savepoint():
                preset = Preset.with_context(lang='en_US').create({
                    'name': name, 'company_id': company.id, 'sequence': seq,
                    'scorecard_family': kind, 'stage_ids': [(6, 0, mine.ids)]})
                req.with_context(lang='en_US').write(
                    {'pb_stage_preset_id': preset.id})
                # OPENROLE P3 (§4.4): the role's interview plan goes with it
                # (format, length, scorecard — never people).
                self._write_preset_plan(preset, self._role_plan(req))
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError) as err:
            _logger.info('pb_hiring: template not made: %s', err)
            return self._refusal('stages', 'template_name', _(
                "That could not be saved. Check your answers and try again."))
        return self._shaped(req, {'template': {'id': preset.id,
                                               'name': preset.name}})

    # =====================================================================
    #  Step 5 — interviews (OPENROLE P3)
    #
    #  A round = a visible stage whose key is in ROUND_KEYS, exactly as
    #  `_pb_rounds()` lists them; its settings live on the role's step for
    #  that stage (made through `_pb_round_step`, the one way steps for a
    #  round are made). They pre-fill the schedule sheet on the board
    #  (`get_schedule_defaults`); `schedule()` itself never reads them.
    # =====================================================================
    def _minutes_usual(self):
        return number(self.env, P_INTERVIEW_DURATION, 45) or 45

    @staticmethod
    def _round_stages(stages):
        """The interview rounds among `stages`, in ROUND_KEYS order."""
        order = {key: n for n, key in enumerate(ROUND_KEYS)}
        out, seen = [], set()
        for st in sorted((s for s in stages if s.pb_key in order),
                         key=lambda s: (order[s.pb_key], s.sequence, s.id)):
            if st.pb_key not in seen:
                seen.add(st.pb_key)
                out.append(st)
        return out

    def _role_rounds(self, req):
        return self._round_stages(req._pb_board_stages())

    @staticmethod
    def _round_steps(req):
        """{stage id: the role's step for it} — lowest sequence when several;
        a step pointing at a hidden stage is simply not looked up."""
        steps = {}
        for step in req.sudo().step_ids.sorted(lambda s: (s.sequence, s.id)):
            if step.stage_id and step.stage_id.id not in steps:
                steps[step.stage_id.id] = step
        return steps

    @staticmethod
    def _emp_row(emp):
        return {'id': emp.id, 'name': emp.name or '', 'role': emp.job_title or ''}

    def _suggest(self, req):
        """One-press interviewers: the hiring manager and the recruiter, as
        employees of the role's company — only those that exist."""
        rec = req.sudo()
        out, seen = [], set()
        manager = rec.requested_by_id
        if manager and manager.active and manager.company_id == rec.company_id:
            out.append(dict(self._emp_row(manager), why='manager'))
            seen.add(manager.id)
        if rec.recruiter_id:
            emp = self.env['hr.employee'].sudo().search(
                [('user_id', '=', rec.recruiter_id.id),
                 ('company_id', '=', rec.company_id.id)], limit=1)
            if emp and emp.id not in seen:
                out.append(dict(self._emp_row(emp), why='recruiter'))
        return out

    @staticmethod
    def _preset_plan(preset):
        """{round key: (format, minutes, scorecard id)} of a template."""
        if not preset:
            return {}
        return {row.stage_key: (row.mode or False, row.minutes or 0,
                                row.scorecard_id.id or False)
                for row in preset.sudo().round_ids}

    def _role_plan(self, req):
        """The same shape for the role's own visible rounds (empty values
        where the round has no step or nothing set)."""
        steps = self._round_steps(req)
        out = {}
        for st in self._role_rounds(req):
            step = steps.get(st.id)
            out[st.pb_key] = (step.pb_mode or False, step.pb_minutes or 0,
                              step.scorecard_id.id or False) \
                if step else (False, 0, False)
        return out

    def _plan_differs(self, req, preset):
        theirs = self._preset_plan(preset)
        empty = (False, 0, False)
        return any(values != theirs.get(key, empty)
                   for key, values in self._role_plan(req).items())

    def _apply_plan(self, req, preset):
        """§4.4: a template's format, length and scorecard onto the role's
        rounds that are in its working set. People and focus are never
        touched; a template with no plan changes nothing."""
        plan = self._preset_plan(preset)
        if not plan:
            return
        rec = req.sudo()
        for st in self._role_rounds(req):
            values = plan.get(st.pb_key)
            if not values:
                continue
            mode, minutes, card = values
            card = self.env['pb.hiring.scorecard'].sudo().browse(card or 0).exists()
            step = rec._pb_round_step(st.pb_key)
            step.write({'pb_mode': mode or False, 'pb_minutes': minutes or 0,
                        'scorecard_id': card.id if card and card.active
                        and card.company_id == rec.company_id else False})

    def _write_preset_plan(self, preset, plan):
        """Put a role's plan into a template, round by round: a round with
        nothing set drops its row. Rounds the role does not show keep the
        template's own row (the template may have stages this role left
        out). As the calling talent lead — the access rows apply."""
        Row = self.env['pb.hiring.stage.preset.round']
        rows = {row.stage_key: row for row in preset.round_ids}
        for key, (mode, minutes, card) in plan.items():
            row = rows.get(key)
            if not (mode or minutes or card):
                if row:
                    row.unlink()
                continue
            vals = {'mode': mode or False, 'minutes': minutes or 0,
                    'scorecard_id': card or False}
            if row:
                row.write(vals)
            else:
                Row.create(dict(vals, preset_id=preset.id, stage_key=key))

    def _interviews_block(self, req=None, company=None, stage_ids=None,
                          preset=None):
        """What step 5, its side card and the rail draw (handover §4.1).
        Before the first save (`req` empty) the rounds of the planned stages
        are shown with the template's plan and nobody on them."""
        Stage = self.env['hr.recruitment.stage'].sudo()
        Card = self.env['pb.hiring.scorecard']
        modes = [[key, label] for key, label in self.env['pb.hiring.interview']
                 ._fields['mode']._description_selection(self.env)]
        usual_len = self._minutes_usual()
        rec = req.sudo() if req else None
        if rec:
            company = rec.company_id
            stages = self._role_rounds(req)
            steps = self._round_steps(req)
            plan = {}
        else:
            company = company or self.env.company
            stages = self._round_stages(Stage.browse(stage_ids or []).exists())
            steps = {}
            plan = self._preset_plan(preset)
        rounds = []
        for st in stages:
            key = st.pb_key
            step = steps.get(st.id)
            if rec:
                usual = rec._pb_scorecard_for(stage_key=key)
            else:
                usual = Card._resolve(company, None, key)
            if step:
                people = step.pb_panel_employee_ids
                mode, minutes = step.pb_mode or False, step.pb_minutes or 0
                card, focus = step.scorecard_id.id or False, step.notes or ''
            else:
                people = self.env['hr.employee']
                mode, minutes, card = plan.get(key, (False, 0, False))
                focus = ''
            rounds.append({
                'stage_id': st.id, 'key': key, 'name': st.name or '',
                'meaning': st.pb_meaning or '',
                'step_id': step.id if step else False,
                'people': [self._emp_row(emp) for emp in people],
                'mode': mode, 'minutes': minutes, 'minutes_usual': usual_len,
                'scorecard_id': card,
                'scorecard_usual': {'id': usual.id, 'name': usual.name or ''}
                if usual else False,
                'focus': focus,
            })
        can_template = bool(self._hiring()._can_write())
        template = rec.pb_stage_preset_id if rec else self.env[
            'pb.hiring.stage.preset']
        named = bool(template and template.active and template._is_named())
        return {
            'rounds': rounds, 'modes': modes, 'lengths': list(LENGTHS),
            'min_minutes': MIN_MINUTES, 'max_minutes': MAX_MINUTES,
            'scorecards': [{'id': c.id, 'name': c.name or ''} for c in
                           Card.sudo().search([('company_id', '=', company.id)])],
            'suggest': self._suggest(req) if rec else [],
            'can_shape': self._can_shape(req) if rec else True,
            'can_template': can_template,
            'template_id': template.id if named else False,
            'template_name': (template.name or '') if named else '',
            'plan_differs': bool(can_template and named
                                 and self._plan_differs(req, template)),
        }

    @api.model
    def interview_people(self, role_id, term=''):
        """Employees of the role's company matching a name (accent-blind),
        at most 20 — the board's own panel list (`_panel_people`).

        OPENROLE P7 (OR16): the board's schedule sheet asks here too when a
        name is typed (its own list stops at 600 people), so the door is the
        sheet's: `_require_recruit(role)` — someone standing in may search
        only on the roles they cover, as they may only arrange on those."""
        self._gate()
        req = self._role(role_id)
        self._hiring()._require_recruit(req)
        q = fold(term or '').strip()
        rows = self._hiring()._panel_people(req.sudo(), limit=5000)
        return [{'id': r['id'], 'name': r['name'], 'role': r['role']}
                for r in rows if not q or q in r['fold']][:20]

    @api.model
    def interview_save(self, role_id, stage_id, vals):
        """Step 5: one round's interviewers, format, length, scorecard and
        focus. Only the keys sent are written. The talent lead, the role's
        recruiter or someone standing in for them (P2's `_shape_gate`)."""
        self._gate()
        req, refused = self._shape_gate(role_id, step='interviews')
        if refused:
            return refused
        vals = vals if isinstance(vals, dict) else {}
        rec = req.sudo()
        stage = self.env['hr.recruitment.stage'].sudo().browse(
            as_id(stage_id)).exists()

        def no(field, message):
            return dict(self._refusal('interviews', field, message),
                        stage_id=stage.id or False,
                        interviews=self._interviews_block(req))

        if not stage or stage.pb_key not in ROUND_KEYS:
            return no('stage', _("That stage is not an interview round."))
        if stage.id not in {st.id for st in self._role_rounds(req)}:
            return no('stage', _("That round is not on this role's stages. "
                                 "Add it back on Stages first."))
        out = {}
        if 'people' in vals:
            raw = vals.get('people') or []
            ids = list(dict.fromkeys(as_id(i) for i in raw if as_id(i))) \
                if isinstance(raw, (list, tuple)) else []
            emps = self.env['hr.employee'].sudo().with_context(
                active_test=False).browse(ids).exists()
            if len(emps) != len(ids):
                return no('people', _(
                    "That person is no longer available. Pick another."))
            if len(emps) > MAX_PANEL:
                return no('people', _("Keep it to %s interviewers or fewer.",
                                      MAX_PANEL))
            for emp in emps:
                if not emp.active:
                    return no('people', _(
                        "%s is no longer with the company. Pick someone else.",
                        emp.name))
                if emp.company_id != rec.company_id:
                    return no('people', _(
                        "%s works for another company. Choose someone in this "
                        "role's company.", emp.name))
            out['pb_panel_employee_ids'] = [(6, 0, emps.ids)]
        if 'mode' in vals:
            mode = vals.get('mode') or False
            if mode and mode not in dict(INTERVIEW_MODES):
                return no('mode', _("That format is not one of the options."))
            out['pb_mode'] = mode
        if 'minutes' in vals:
            raw = vals.get('minutes')
            try:
                minutes = int(raw or 0)
                valid = minutes == 0 or MIN_MINUTES <= minutes <= MAX_MINUTES
            except (TypeError, ValueError, OverflowError):
                valid = False
            if not valid or isinstance(raw, bool):
                return no('minutes', _("Type a length from 15 to 240 minutes."))
            out['pb_minutes'] = minutes
        if 'scorecard_id' in vals:
            cid = as_id(vals.get('scorecard_id'))
            card = self.env['pb.hiring.scorecard'].sudo().with_context(
                active_test=False).browse(cid).exists() if cid else False
            if cid and not (card and card.active
                            and card.company_id == rec.company_id):
                return no('scorecard_id', _(
                    "That scorecard is not in use here. Pick another."))
            out['scorecard_id'] = card.id if card else False
        if 'focus' in vals:
            out['notes'] = str(vals.get('focus') or '').strip()[:FOCUS_LIMIT] \
                or False
        req.lock_for_update()
        try:
            with self.env.cr.savepoint():
                # sudo: the gate above passed; steps for a round are made
                # through the one seam (`_pb_round_step`), as the board does.
                step = rec._pb_round_step(stage.pb_key)
                if out:
                    step.write(out)
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError, ValueError,
                TypeError) as err:
            _logger.info('pb_hiring: interview round not saved: %s', err)
            return no('', _(
                "That could not be saved. Check your answers and try again."))
        return {'ok': True, 'step_id': step.id,
                'interviews': self._interviews_block(req),
                'checks': self._checks(req)}

    @api.model
    def template_plan_save(self, role_id):
        """The talent lead puts this role's interview plan into the template
        it follows (§4.4). Format, length and scorecard only."""
        self._gate()
        if not self._hiring()._can_write():
            raise AccessError(_("Changing a template is for the talent lead."))
        req = self._role(role_id, 'write')
        if req.state != 'setup':
            # OPENROLE P6: templates are changed from a role being set up
            return dict(self._refusal('interviews', '', _(
                "Change a template from a role that is being set up.")),
                locked=True, interviews=self._interviews_block(req))
        preset = req.sudo().pb_stage_preset_id
        if not (preset and preset.active and preset._is_named()):
            return dict(self._refusal('interviews', 'template', _(
                "This role does not follow a named template, so there is no "
                "template to save to.")), interviews=self._interviews_block(req))
        try:
            with self.env.cr.savepoint():
                self._write_preset_plan(
                    self.env['pb.hiring.stage.preset'].browse(preset.id),
                    self._role_plan(req))
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError) as err:
            _logger.info('pb_hiring: interview plan not saved: %s', err)
            return dict(self._refusal('interviews', 'template', _(
                "That could not be saved. Check your answers and try again.")),
                interviews=self._interviews_block(req))
        return {'ok': True, 'interviews': self._interviews_block(req),
                'template': {'id': preset.id, 'name': preset.name or ''}}

    def _interviews_row(self, req):
        """The Check row for step 5 — never a blocker (§5.1)."""
        rounds = self._role_rounds(req)
        if not rounds:
            return _("Interviews: no interview rounds"), ''
        steps = self._round_steps(req)
        empty = [st.name for st in rounds
                 if not (steps.get(st.id) and steps[st.id].pb_panel_employee_ids)]
        n, staffed = len(rounds), len(rounds) - len(empty)
        rounds_word = _("1 round") if n == 1 else _("%s rounds", n)
        if not staffed:
            people_word = _("no interviewers yet")
        elif staffed == 1:
            people_word = _("1 has interviewers")
        else:
            people_word = _("%s have interviewers", staffed)
        line = _("Nobody yet for %s. Choose them when you book.",
                 ', '.join(empty)) if empty and staffed else ''
        return _("Interviews: %(rounds)s · %(people)s", rounds=rounds_word,
                 people=people_word), line

    # =====================================================================
    #  Step 6 — the advert (OPENROLE P4)
    #
    #  The advert is the role's numbered `pb.hiring.jd` versions. While a role
    #  is set up there is ONE working draft: picking a template or typing the
    #  title rewrites the newest version while it is a draft; a new version
    #  is made only when there is none or the newest is final. The body is
    #  edited in the advert's own form, in a dialog (`advert_edit_action`);
    #  nothing here is a rich-text editor. At Open a written draft is made
    #  final (`open()`), which makes it the advert in use.
    #
    #  Gate (handover §3.2): the advert's own rule — any recruiter who may
    #  act on the role (`_role(…, 'write')` = access + company +
    #  `_require_recruit`), the role being set up. NOT `_shape_gate`.
    # =====================================================================
    @staticmethod
    def _newest_advert(req):
        return req.sudo().jd_ids.sorted(lambda j: (j.version, j.id),
                                        reverse=True)[:1]

    @staticmethod
    def _advert_text(body):
        """The words of an advert body ('' when the html holds none)."""
        if is_html_empty(body or ''):
            return ''
        return (html2plaintext(body or '') or '').strip()

    def _advert_words(self, body):
        return len(self._advert_text(body).split())

    def _advert_written(self, jd):
        return bool(jd) and bool(self._advert_text(jd.body))

    def _jd_templates(self, company):
        return self.env['pb.hiring.jd.template'].sudo().search(
            [('company_id', '=', company.id)])

    def _advert_block(self, req=None, company=None):
        """What step 6, its side card and the rail draw (handover §3.1)."""
        Model = self.env['pb.hiring.requisition']
        rec = req.sudo() if req else None
        company = rec.company_id if rec else (company or self.env.company)
        probe = rec or Model.new({'company_id': company.id})
        usual = self.env['pb.hiring.jd.template']._for_role(probe)
        templates = [{'id': t.id, 'name': t.name or '', 'family': t.family or '',
                      'usual': t == usual} for t in self._jd_templates(company)]
        out = {'templates': templates, 'draft': False, 'shared': False,
               'comments': [], 'comments_n': 0, 'share_to': False,
               'can_edit': True}
        if not rec:
            return out
        jd = self._newest_advert(req)
        if jd:
            out['draft'] = {
                'jd_id': jd.id, 'version': jd.version or 1,
                'title': jd.title or '', 'summary': jd.summary or '',
                'body': str(jd.body or ''),
                'words': self._advert_words(jd.body),
                'template_id': jd.template_id.id or False,
                'template_name': jd.template_id.name or '',
                'state': jd.state,
            }
            if jd.shared_with_id:
                out['shared'] = {'name': jd.shared_with_id.name or '',
                                 'on': self._day(jd.shared_on)}
            comments = jd.comment_ids.sorted('id', reverse=True)
            out['comments_n'] = len(comments)
            out['comments'] = [{'who': c.author_name or '',
                                'when': self._day(c.create_date),
                                'text': c.body or ''} for c in comments[:5]]
        manager = jd._jd_manager() if jd else (
            rec.asked_employee_id or rec.requested_by_id
            or rec.reporting_manager_id)
        out['share_to'] = {'id': manager.id, 'name': manager.name or ''} \
            if manager else False
        out['can_edit'] = bool(self._hiring()._can_recruit(req))
        # OPENROLE P6 (§3.2): on an open role a written draft that is not
        # the advert in use can be made the advert in use here; a role
        # already advertised with older words offers Republish.
        live = self._mode(req) == 'live'
        out['can_make_final'] = bool(
            live and jd and jd.state == 'draft' and self._advert_written(jd)
            and jd != rec.jd_current_id)
        out['stale'] = bool(live and rec.published and rec.advert_stale)
        return out

    def _advert_gate(self, role_id):
        """(role, refusal) for the advert verbs: the advert's own rule (any
        recruiter who may act on the role) while it is set up or open; a
        filled or closed role is read-only (`_edit_rule`, OPENROLE P6)."""
        req = self._role(role_id, 'write')
        return req, self._locked(req, 'advert')

    def _advert_reply(self, req, extra=None):
        out = {'ok': True, 'advert': self._advert_block(req),
               'checks': self._checks(req)}
        out.update(extra or {})
        return out

    def _working_advert(self, req, empty=False):
        """The draft step 6 writes into: the newest version while it is a
        draft; otherwise a new version — carrying the final one's words when
        the newest is final (a new version starts from what is in use); when
        the role has none, from the usual template, or with an empty body
        when `empty` (the title / summary save, handover §3.2)."""
        Jd = self.env['pb.hiring.jd'].sudo()
        newest = self._newest_advert(req)
        if newest and newest.state == 'draft':
            return newest
        rec = req.sudo()
        if newest:
            return Jd.create({
                'requisition_id': rec.id, 'title': newest.title or rec.title,
                'body': newest.body or '', 'summary': newest.summary or False,
                'template_id': newest.template_id.id or False})
        if empty:
            return Jd.create({'requisition_id': rec.id, 'title': rec.title,
                              'body': ''})
        words = rec._pb_advert_from_template(needs=True)
        return Jd.create({
            'requisition_id': rec.id, 'title': words['title'] or rec.title,
            'body': words['body'], 'summary': words['summary'],
            'template_id': words['template'].id or False})

    @api.model
    def advert_start(self, role_id, template_id):
        """Write the advert from a template (handover §3.2). A draft is
        overwritten; a new version only when there is none or the newest is
        final. The role's advert template follows."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        rec = req.sudo()
        tpl = self.env['pb.hiring.jd.template'].sudo().browse(
            as_id(template_id)).exists()
        if not tpl or not tpl.active or tpl.company_id != rec.company_id:
            return self._refusal('advert', 'template', _(
                "That template is no longer there. Pick another."))
        words = rec._pb_advert_from_template(tpl, needs=True)
        req.lock_for_update()
        try:
            with self.env.cr.savepoint():
                # sudo: the gate above passed (the advert's own rule, as on
                # the Details tab); the versions are written as the system.
                newest = self._newest_advert(req)
                vals = {'title': words['title'] or rec.title,
                        'body': words['body'], 'summary': words['summary'],
                        'template_id': tpl.id}
                if newest and newest.state == 'draft':
                    newest.write(vals)
                else:
                    self.env['pb.hiring.jd'].sudo().create(
                        dict(vals, requisition_id=rec.id))
                rec.write({'jd_template_id': tpl.id})
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError) as err:
            _logger.info('pb_hiring: advert not written: %s', err)
            return self._refusal('advert', 'template', _(
                "That could not be saved. Check your answers and try again."))
        return self._advert_reply(req)

    @api.model
    def advert_save(self, role_id, vals):
        """The advert's title and one-line summary, as plain text. Nothing
        else in `vals` is read (test 4)."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        vals = vals if isinstance(vals, dict) else {}
        out = {}
        for key, limit in ADVERT_LIMITS.items():
            if key in vals:
                text = ' '.join(str(vals.get(key) or '').split())[:limit]
                out[key] = text or False
        if 'title' in out and not out['title']:
            return self._refusal('advert', 'advert_title',
                                 _("Give the advert a title."))
        if not out:
            return self._advert_reply(req)
        req.lock_for_update()
        try:
            with self.env.cr.savepoint():
                self._working_advert(req, empty=True).write(out)
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError) as err:
            _logger.info('pb_hiring: advert not saved: %s', err)
            return self._refusal('advert', '', _(
                "That could not be saved. Check your answers and try again."))
        return self._advert_reply(req)

    @api.model
    def advert_edit_action(self, role_id):
        """The advert's own slim form in a dialog, on the working draft (made
        from the usual template when the role has none)."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        req.lock_for_update()
        jd = self._working_advert(req)
        view = self.env.ref('pb_hiring.view_pb_hiring_jd_studio_body')
        return {
            'ok': True,
            'action': {
                'type': 'ir.actions.act_window', 'res_model': 'pb.hiring.jd',
                'res_id': jd.id, 'name': _("Edit the advert"),
                'view_mode': 'form', 'views': [[view.id, 'form']],   # RC13
                'target': 'new',
                'context': {'dialog_size': 'extra-large'},
            },
        }

    @api.model
    def advert_share(self, role_id, employee_id=False):
        """Email the draft to the hiring manager for comments — an explicit
        press; the screen's confirm names the person."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        jd = self._newest_advert(req)
        if not (jd and jd.state == 'draft' and self._advert_written(jd)):
            return self._refusal('advert', 'share', _("Write the advert first."))
        employee = None
        if as_id(employee_id):
            employee = self.env['hr.employee'].sudo().browse(
                as_id(employee_id)).exists()
            if not employee or (employee.company_id
                                and employee.company_id != req.company_id):
                return self._refusal('advert', 'share', _(
                    "Choose someone who works in this role's company."))
        try:
            with self.env.cr.savepoint():
                sent = jd.sudo().action_share(employee or None)
        except AccessError:
            raise
        except UserError as err:
            return self._refusal('advert', 'share', str(err))
        return self._advert_reply(req, {'mailed': bool(sent.get('mailed')),
                                        'who': sent.get('who') or ''})

    @api.model
    def advert_make_final(self, role_id):
        """OPENROLE P6: on an open role, the newest written draft becomes the
        advert in use — the advert's own "Make final" (`action_make_final`),
        behind the same gate the role page's press has (`_require_recruit`
        on the role, `_act_make_final`)."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        jd = self._newest_advert(req)
        if not (jd and jd.state == 'draft' and self._advert_written(jd)):
            return self._refusal('advert', 'make_final', _(
                "Write the advert first."))
        try:
            with self.env.cr.savepoint():
                jd.sudo().action_make_final()
        except UserError as err:
            return self._refusal('advert', 'make_final', str(err))
        return self._advert_reply(req)

    @api.model
    def advert_republish(self, role_id):
        """OPENROLE P6: the role page's "Republish" (`_act_republish`) — the
        job-board packs are made again from the advert in use."""
        self._gate()
        req, refused = self._advert_gate(role_id)
        if refused:
            return refused
        if not req.sudo().published:
            return self._refusal('advert', 'republish', _(
                "It is not advertised yet."))
        try:
            with self.env.cr.savepoint():
                self.env['pb.hiring.posting'].publish_for(req.id)
        except UserError as err:
            return self._refusal('advert', 'republish', str(err))
        return self._advert_reply(req)

    def _advert_row(self, req):
        """The Check row for step 6 — never a blocker."""
        jd = self._newest_advert(req)
        if not self._advert_written(jd):
            return _("Advert: not written yet — the usual template is used "
                     "when you publish")
        words = self._advert_words(jd.body)
        if jd.template_id:
            return _("Advert: %(name)s · %(n)s words", name=jd.template_id.name,
                     n=words)
        return _("Advert: %s words", words)

    def _advert_lines(self, req):
        """What Open does with the advert, in true words (handover §3.3): a
        written draft becomes the advert in use. What happens to referrals
        is the plan's (OPENROLE P5, `_place_lines`)."""
        jd = self._newest_advert(req)
        if not (jd and jd.state == 'draft' and self._advert_written(jd)):
            return []
        return [_("The advert you wrote becomes the advert in use.")]

    def _make_advert_final(self, req):
        """At Open: the newest version, when it is a draft with words, is
        made final — it becomes the advert in use (`_become_current`). No
        advert, or an empty one: nothing (Publish still writes one)."""
        jd = self._newest_advert(req)
        if jd and jd.state == 'draft' and self._advert_written(jd):
            # sudo: the caller passed `open()`'s gate; the same press the
            # Details tab's "Make it final" does as the system.
            jd.sudo().action_make_final()
            return jd
        return False

    # =====================================================================
    #  Step 7 — the application form (OPENROLE P4)
    #
    #  A role always holds its OWN copy of a form template (`pb_form_id`,
    #  made on create). The studio swaps the copy for another template's,
    #  takes questions off it, puts the template's questions back and makes
    #  one required or not — on the copy only; a template is never changed
    #  here. Gate: P2's `_shape_gate(step='form')` and no candidate yet.
    # =====================================================================
    def _kind_words(self):
        """The kind of a question as a person says it (by how the page
        draws it)."""
        return {
            'text': _("Short answer"), 'textarea': _("Long answer"),
            'email': _("Email address"), 'tel': _("Phone number"),
            'country': _("Country"), 'file': _("File"),
            'portfolio': _("File or link"), 'money': _("Amount"),
            'choice': _("One choice"), 'multi': _("Several choices"),
            'yes_no': _("Yes or no"), 'number': _("Number"), 'date': _("Date"),
            'url': _("Link"), 'consent': _("Tick to agree"),
        }

    def _question_row(self, fld, kinds):
        loc = fld.with_context(lang=self.env.lang)
        label = loc.label or fld.key
        kind = kinds.get(fld.widget, '')
        if fold(kind) == fold(label):
            kind = ''                   # "Email address · Email address" says nothing
        return {'id': fld.id, 'key': fld.key, 'label': label,
                'kind_label': kind,
                'required': bool(fld.required or fld.locked),
                'locked': bool(fld.locked), 'builtin': bool(fld.builtin)}

    @staticmethod
    def _shape_of(form):
        return {f.key: bool(f.required or f.locked) for f in form.field_ids}

    def _answered(self, req):
        """Has anybody applied to this role yet (archived candidates too)?"""
        return bool(self.env['hr.applicant'].sudo().with_context(
            active_test=False).search_count([('pb_requisition_id', '=', req.id)],
                                            limit=1))

    def _form_templates(self, company):
        return self.env['pb.hiring.form'].sudo().search(
            [('company_id', '=', company.id), ('is_template', '=', True)])

    def _form_block(self, req=None, company=None):
        """What step 7, its side card and the rail draw (handover §4.1).
        Before the first save the default template is shown for reading."""
        Form = self.env['pb.hiring.form'].sudo()
        rec = req.sudo() if req else None
        company = rec.company_id if rec else (company or self.env.company)
        kinds = self._kind_words()
        if rec:
            mine = rec.pb_form_id
            if not mine:
                mine = rec._pb_ensure_form()
            origin = mine.with_context(active_test=False).origin_template_id \
                if mine else Form
        else:
            mine = Form
            origin = Form._default_template(company)
        templates = [{'id': t.id, 'name': t.with_context(lang=self.env.lang).name or '',
                      'n_fields': len(t.field_ids), 'usual': bool(t.is_default),
                      'current': bool(origin) and t == origin}
                     for t in self._form_templates(company)]
        shown = mine or origin
        block = {'templates': templates, 'mine': False,
                 'can_shape': self._can_shape(req) if rec else True,
                 'can_build': bool(self._hiring()._can_write()),
                 'answered': self._answered(req) if rec else False}
        if not shown:
            return block
        fields_ = shown.field_ids.sorted(lambda f: (f.sequence, f.id))
        keys = set(fields_.mapped('key'))
        removed = []
        if mine and origin:
            for fld in origin.field_ids.sorted(lambda f: (f.sequence, f.id)):
                if fld.key not in keys:
                    row = self._question_row(fld, kinds)
                    removed.append({'origin_field_id': fld.id, 'key': fld.key,
                                    'label': row['label'],
                                    'kind_label': row['kind_label']})
        block['mine'] = {
            'id': mine.id if mine else False,
            'name': shown.with_context(lang=self.env.lang).name or '',
            'origin_id': origin.id if origin else False,
            'origin_name': origin.with_context(lang=self.env.lang).name or ''
            if origin else '',
            'preview_url': '/hiring/preview/%s' % shown.id,
            'languages': [lang_word(code) for code in shown._pb_langs()],
            'fields': [self._question_row(f, kinds) for f in fields_],
            'removed': removed,
            'changed': bool(mine and origin)
            and self._shape_of(mine) != self._shape_of(origin),
        }
        return block

    def _form_gate(self, role_id):
        """(role, refusal) for the form verbs: P2's shaping rule, the role
        being set up, and nobody has applied with the form yet."""
        req, refused = self._shape_gate(role_id, step='form')
        if refused:
            return req, dict(refused, form=self._form_block(req))
        if self._answered(req):
            return req, dict(self._refusal('form', '', _(
                "People have already applied with this form, so it stays as "
                "it is.")), form=self._form_block(req))
        rec = req.sudo()
        if not rec.pb_form_id:
            rec._pb_ensure_form()
        return req, None

    def _form_reply(self, req, extra=None):
        out = {'ok': True, 'form': self._form_block(req),
               'checks': self._checks(req)}
        out.update(extra or {})
        return out

    def _form_no(self, req, field, message):
        return dict(self._refusal('form', field, message),
                    form=self._form_block(req))

    def _form_try(self, req, fn):
        """Run one form change in a savepoint; a refusal in plain words."""
        req.lock_for_update()
        try:
            with self.env.cr.savepoint():
                fn()
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError) as err:
            _logger.info('pb_hiring: application form not changed: %s', err)
            return self._form_no(req, '', _(
                "That could not be saved. Check your answers and try again."))
        return None

    def _use_form(self, req, src):
        # sudo: `_form_gate` passed; the copy is made as the system, as the
        # board's `form_copy_to_role` does (that verb keeps `_require_write`).
        return self._form_try(req, lambda: req.sudo()._pb_use_form(src))

    @api.model
    def form_pick(self, role_id, template_id):
        """This role gets its own copy of another form template."""
        self._gate()
        req, refused = self._form_gate(role_id)
        if refused:
            return refused
        src = self.env['pb.hiring.form'].sudo().browse(as_id(template_id)).exists()
        if not (src and src.active and src.is_template
                and src.company_id == req.company_id):
            return self._form_no(req, 'template', _(
                "That form is no longer there. Pick another."))
        return self._use_form(req, src) or self._form_reply(req)

    @api.model
    def form_reset(self, role_id):
        """Back to a fresh copy of the template the role's form came from."""
        self._gate()
        req, refused = self._form_gate(role_id)
        if refused:
            return refused
        origin = req.sudo().pb_form_id.with_context(
            active_test=False).origin_template_id
        if not origin:
            return self._form_no(req, 'template', _(
                "The form this one came from is no longer there. Pick a form "
                "above."))
        return self._use_form(req, origin) or self._form_reply(req)

    def _my_question(self, req, field_id):
        fld = self.env['pb.hiring.form.field'].sudo().browse(
            as_id(field_id)).exists()
        return fld if fld and fld.form_id == req.sudo().pb_form_id else False

    @api.model
    def form_field_off(self, role_id, field_id):
        """Take a question off this role's form (never a locked one)."""
        self._gate()
        req, refused = self._form_gate(role_id)
        if refused:
            return refused
        fld = self._my_question(req, field_id)
        if not fld:
            return self._form_no(req, 'question', _(
                "That question is no longer on the form."))
        if fld.locked:
            return self._form_no(req, 'question', _(
                "%s is always asked.", fld.with_context(lang=self.env.lang).label))
        label = fld.with_context(lang=self.env.lang).label or fld.key
        key = fld.key
        refused = self._form_try(req, fld._pb_remove)
        return refused or self._form_reply(req, {'removed_key': key,
                                                 'removed_label': label})

    @api.model
    def form_field_on(self, role_id, origin_field_id):
        """Put a question of the form's template back, at its place in the
        template, in every language."""
        self._gate()
        req, refused = self._form_gate(role_id)
        if refused:
            return refused
        mine = req.sudo().pb_form_id
        origin = mine.with_context(active_test=False).origin_template_id
        src = self.env['pb.hiring.form.field'].sudo().browse(
            as_id(origin_field_id)).exists()
        if not (src and origin and src.form_id == origin):
            return self._form_no(req, 'question', _(
                "That question is not on the form this one came from."))
        if src.key in set(mine.field_ids.mapped('key')):
            return self._form_no(req, 'question', _(
                "That question is already on the form."))
        Hiring = self.env['pb.hiring']

        def put_back():
            # its place: just after the nearest question that comes before it
            # in the template (sequences are clean tens after the first pass)
            Hiring._pb_resequence(mine)
            have = {f.key: f for f in mine.field_ids}
            order = origin.field_ids.sorted(lambda f: (f.sequence, f.id)).mapped('key')
            before = [k for k in order[:order.index(src.key)] if k in have]
            src._pb_copy_to(mine, (have[before[-1]].sequence + 1) if before else 0)
            mine.invalidate_recordset(['field_ids'])
            Hiring._pb_resequence(mine)
        return self._form_try(req, put_back) or self._form_reply(req)

    @api.model
    def form_field_required(self, role_id, field_id, required):
        """Make one question required or not (never a locked one)."""
        self._gate()
        req, refused = self._form_gate(role_id)
        if refused:
            return refused
        fld = self._my_question(req, field_id)
        if not fld:
            return self._form_no(req, 'question', _(
                "That question is no longer on the form."))
        if fld.locked:
            return self._form_no(req, 'question', _(
                "%s is always asked.", fld.with_context(lang=self.env.lang).label))
        return self._form_try(req, lambda: fld.write({'required': bool(required)})) \
            or self._form_reply(req)

    def _form_row(self, req):
        """The Check row for step 7 — never a blocker."""
        form = req.sudo().pb_form_id
        if not form:
            return _("Application form: the usual form is used")
        n = len(form.field_ids)
        name = form.with_context(lang=self.env.lang).name or ''
        return _("Application form: %(name)s · 1 question", name=name) if n == 1 \
            else _("Application form: %(name)s · %(n)s questions", name=name, n=n)

    # =====================================================================
    #  Step 8 — where it goes (OPENROLE P5)
    #
    #  The places a role will be seen, chosen while it is set up and acted on
    #  ONLY by `open()`: the careers page (`publish_for`), referrals (the body
    #  of `p7_referrals`), and for boards, social networks and agencies a row
    #  on the role's publishing panel — nothing is ever sent to an outside
    #  board from here (handover §2). "Ready" reuses the panel's meanings
    #  (FACTS §7.4): careers and referrals always; an agency when there is one
    #  to choose; a board when it can be emailed (`can_send`) or its board
    #  connection is ready (`_workspace_connection`, no job needed).
    #
    #  Until step 8 is saved (`pb_plan_set` False) the plan is the usual one:
    #  the careers page, and referrals where the company lets them open by
    #  themselves. A confidential role or a quiet replacement is never
    #  advertised: every row locked, the plan empty.
    # =====================================================================
    def _quiet_why(self, rec):
        """'' or why this role is never advertised (the referral refusal's
        own test: confidential, or a quiet replacement)."""
        if rec.is_confidential:
            return _("A confidential role is never advertised")
        if rec.role_type in SENSITIVE_TYPES:
            return _("A quiet replacement is never advertised")
        return ''

    def _place_channels(self, probe, company):
        """The company's channels that apply to this role's country."""
        Channel = self.env['pb.hiring.channel'].sudo()
        if not Channel.with_context(active_test=False).search_count(
                [('company_id', '=', company.id)]):
            Channel._ensure_for(company)    # the panel's own seed, for a new company
        return Channel._for_company(company).filtered(
            lambda ch: ch._applies_to(probe))

    @staticmethod
    def _by_hand(ch):
        """OPENROLE P8 (D3): a board or social channel somebody posts to by
        hand — every one except the catalogue's feed and discovery routes
        (Careerjet, Jooble, Google job search), which are fed from the
        careers page and never posted by hand."""
        return ch.kind in ('board', 'social') and ch.key not in NOT_BY_HAND

    def _place_ready(self, channels, company):
        """{channel id: ready?} — the panel's own meanings, no job needed.
        OPENROLE P8 (D3, owner 2026-12-13): a board you post to by hand is
        ready once it applies to the role and is switched on (the only
        channels listed) — no contact email or checked connection needed."""
        hiring = self._hiring()
        agencies = None
        out = {}
        for ch in channels:
            if ch.kind in ('careers', 'referral'):
                ok = True
            elif ch.kind == 'agency':
                if agencies is None:
                    agencies = hiring._safe(lambda: hiring._agencies(), default=[])
                ok = bool(agencies)
            elif self._by_hand(ch):
                ok = True
            else:
                # feed / discovery routes: unchanged (P5)
                ok = bool(ch.contact_email and ch.platform_id)      # can_send
                provider = BOARD_PROVIDERS.get(ch.key)
                if not ok and provider:
                    ok = bool(hiring._safe(
                        lambda p=provider: hiring._workspace_connection(
                            p, company)['ready'], default=False))
            out[ch.id] = ok
        return out

    def _place_state(self, req=None, company=None):
        """(probe, company, channels, ready, planned) for a role — or, with
        no role, for a new one in `company` (blank())."""
        if req:
            probe = req.sudo()
            company = probe.company_id or self.env.company
        else:
            company = company or self.env.company
            probe = self.env['pb.hiring.requisition'].sudo().new(
                {'company_id': company.id})
        channels = self._place_channels(probe, company)
        ready = self._place_ready(channels, company)
        if self._quiet_why(probe):
            planned = channels.browse()
        elif req and probe.pb_plan_set:
            chosen = probe.pb_plan_channel_ids
            planned = channels.filtered(
                lambda ch: ch in chosen and ready.get(ch.id))
        else:
            # the usual places: careers, and referrals where they open by
            # themselves in this company
            auto = flag(self.env, P_REFERRAL_AUTO)
            planned = channels.filtered(
                lambda ch: ready.get(ch.id) and (
                    ch.kind == 'careers' or (ch.kind == 'referral' and auto)))
        return probe, company, channels, ready, planned

    @staticmethod
    def _ranked(planned):
        """Planned places in the order the step lists them: the careers page,
        referrals, boards and networks, agencies."""
        return planned.sorted(lambda ch: (PLACE_RANK.get(ch.kind, 9), ch.sequence, ch.id))

    def _place_does(self, kind, ch=None):
        """The true sentence of what Open does for a place."""
        if ch is not None and self._by_hand(ch):
            # OPENROLE P8 (D3): nothing is sent; Open makes its publishing
            # row "not posted" and the role's publishing lists it to do
            return _("You post it yourself after opening — the role's "
                     "publishing reminds you.")
        if kind == 'careers':
            return _("Goes on your careers page when you open the role")
        if kind == 'referral':
            return _("Staff can refer people once the advert is in use")
        if kind == 'agency':
            return _("Choose agencies from the role's page after opening")
        return _("You post it from the role's page after opening — nothing "
                 "is sent now")

    def _places_block(self, req=None, company=None):
        """What step 8, its side card and the rail draw (handover §4.1)."""
        probe, company, channels, ready, planned = self._place_state(
            req, company)
        quiet = self._quiet_why(probe)
        kinds = selection_labels(self.env, 'pb.hiring.channel', 'kind')
        rows = []
        for index, ch in enumerate(channels):
            ok = bool(ready.get(ch.id))
            rows.append({
                'channel_id': ch.id, 'key': ch.key, 'name': seed_text(ch.name),
                'kind': ch.kind,
                'kind_line': _(kinds[ch.kind]) if kinds.get(ch.kind) else '',
                'icon': CHANNEL_ICONS.get(ch.kind, 'link'),
                'ready': ok,
                'why_not': '' if ok else _("Not set up for %s yet",
                                           company.name or ''),
                'on': ch in planned,
                'locked': bool(quiet), 'locked_why': quiet,
                'does': self._place_does(ch.kind, ch),
                '_order': (0, PLACE_RANK.get(ch.kind, 9), index) if ok
                else (1, 0, index),
            })
        rows.sort(key=lambda row: row['_order'])
        for row in rows:
            row.pop('_order')
        names = [seed_text(n) for n in self._ranked(planned).mapped('name')]
        return {
            'rows': rows,
            'ready_n': len([row for row in rows if row['ready']]),
            'planned_n': len(planned), 'planned': names,
            'has_careers': any(ch.kind == 'careers' for ch in planned),
            'confidential': bool(quiet), 'quiet_line': quiet,
            'usual': not (req and probe.pb_plan_set),
            # The agency chooser is not built: adding an agency to a role
            # emails the hiring manager and the agency at once
            # (`requisition_a3.write` → `_tell_them_about_the_agency`), so the
            # studio stores no agency (handover §4.2).
            'agencies': False,
            'can_edit': bool(self._hiring()._can_recruit(req)) if req else True,
            'can_setup': bool(self._hiring()._can_write()),
            'company_id': company.id, 'company': company.name or '',
        }

    def _places_gate(self, role_id):
        """(role, refusal) for the place verbs: `_gate()` by the caller, then
        access + company + `_require_recruit` (`_role(…, 'write')`), and the
        role still being set up — the rule publishing has today."""
        req = self._role(role_id, 'write')
        if req.state != 'setup':
            # OPENROLE P6 (§3.2): read-only once open ("Where it is now")
            return req, dict(self._locked(req, 'places') or self._refusal(
                'places', '', _("It is open already. Change where it goes "
                                "from the role's publishing.")), locked=True)
        return req, None

    def _places_reply(self, req):
        return {'ok': True, 'places': self._places_block(req),
                'checks': self._checks(req)}

    @api.model
    def places_save(self, role_id, channel_ids, agency_ids=None):
        """Keep the places chosen on step 8. Only channels that apply, are
        ready and are not locked are kept; anything else is dropped without
        a word. `agency_ids` is accepted and NOT stored (see `agencies` in
        the block)."""
        self._gate()
        req, refused = self._places_gate(role_id)
        if refused:
            return refused
        probe, company, channels, ready, planned = self._place_state(req)
        if self._quiet_why(probe):
            return self._places_reply(req)          # stores nothing
        wanted = {as_id(x) for x in (channel_ids if isinstance(
            channel_ids, (list, tuple)) else [])}
        keep = channels.filtered(
            lambda ch: ch.id in wanted and ready.get(ch.id))
        req.write({'pb_plan_channel_ids': [(6, 0, keep.ids)],
                   'pb_plan_set': True})
        return self._places_reply(req)

    @api.model
    def places_reset(self, role_id):
        """Back to the usual places."""
        self._gate()
        req, refused = self._places_gate(role_id)
        if refused:
            return refused
        req.write({'pb_plan_set': False, 'pb_plan_channel_ids': [(5, 0, 0)]})
        return self._places_reply(req)

    def _places_row(self, req, state=None):
        """The Check row for step 8 — never a blocker."""
        if self._mode(req) != 'setup':
            # OPENROLE P6: where it is now, not the plan
            if self._quiet_why(req.sudo()):
                return _("Where it goes: kept quiet — only the hiring team "
                         "sees it")
            live = [row['name'] for row in (self._where_now(req) or [])
                    if row['live']]
            return _("Where it is now: %s", ', '.join(live)) if live else \
                _("Where it is now: not advertised anywhere")
        probe, company, channels, ready, planned = state or self._place_state(req)
        if self._quiet_why(probe):
            return _("Where it goes: kept quiet — only the hiring team sees it")
        if not planned:
            return _("Where it goes: nowhere yet — it opens without being "
                     "advertised")
        return _("Where it goes: %s", ', '.join(
            seed_text(n) for n in self._ranked(planned).mapped('name')))

    def _place_lines(self, req, state=None):
        """What Open does with the places, in true words (handover §4.3 and
        addendum item 1)."""
        probe, company, channels, ready, planned = state or self._place_state(req)
        if self._quiet_why(probe):
            return [_("It is not advertised anywhere: only the hiring team "
                      "sees it.")]
        kinds = set(planned.mapped('kind'))
        jd = self._newest_advert(req)
        written = bool(jd and jd.state == 'draft' and self._advert_written(jd))
        lines = []
        if 'careers' in kinds:
            if not written and not probe.jd_current_id:
                lines.append(_("An advert is written from the usual template."))
            lines.append(_("It goes on your careers page."))
        final = written or probe._pb_has_final_jd() or 'careers' in kinds
        if 'referral' in kinds:
            if not final:
                lines.append(_("Referrals open once the advert is written."))
            elif flag(self.env, P_REFERRAL_AUTO) and \
                    flag(self.env, P_REFERRAL_ANNOUNCE):
                lines.append(_("The role opens to referrals, and colleagues "
                               "get an email about it."))
            else:
                lines.append(_("The role opens to referrals."))
        elif any(ch.kind == 'referral' for ch in channels):
            lines.append(_("Referrals stay closed."))
        later = planned.filtered(
            lambda ch: ch.kind in ('board', 'social', 'agency'))
        if later:
            lines.append(_("Still to do from the role's page: %s. Nothing is "
                           "sent now.", ', '.join(
                               seed_text(n) for n in self._ranked(later).mapped('name'))))
        if not planned:
            lines.append(_("It is not advertised anywhere yet."))
        return lines

    def _settle_places(self, req, planned):
        """After the role opened: referrals as the plan says, and a row on
        the publishing panel for each board, network or agency planned."""
        rec = req.sudo()
        kinds = set(planned.mapped('kind'))
        if 'referral' in kinds:
            # the body of `p7_referrals` (on), with its own refusal rules
            if not rec.referral_open and rec.state == 'open' \
                    and not rec._pb_referral_refusal():
                rec.write({'referral_open': True})
        elif rec.referral_open:
            rec.write({'referral_open': False})     # its off branch
        # The panel's own seam (`_p7_rows`): every place that applies gets its
        # row (not posted) NOW, the planned boards, networks and agencies
        # among them. Made here, in the opening's transaction, the role page's
        # first two panel reads (the quiet one and "Open the role's
        # publishing") only read — two reads that both made the rows raced
        # into "A role is on each channel once" (ledger OR25).
        self._hiring()._p7_rows(rec)

    def _places_done(self, req, planned):
        """`open()`'s reply for the done card: each planned place, done or
        still to do, with the one door to the role's publishing."""
        rec = req.sudo()
        out = []
        for ch in self._ranked(planned):
            if ch.kind == 'careers':
                done = bool(rec.job_id and rec.job_id.website_published)
                line = _("On your careers page") if done else \
                    _("Not on the careers page yet")
            elif ch.kind == 'referral':
                done = bool(rec.referral_open and rec.state == 'open')
                line = _("Open to referrals") if done else \
                    _("Referrals open once the advert is written")
            elif ch.kind == 'agency':
                done, line = False, _("Choose agencies from the role's page")
            else:
                done, line = False, _("Post it from the role's page")
            out.append({'name': seed_text(ch.name), 'kind': ch.kind,
                        'icon': CHANNEL_ICONS.get(ch.kind, 'link'),
                        'done': done, 'line': line,
                        'door': False if done else 'panel'})
        return out

    # =====================================================================
    #  Step 9's card — after the offer (OPENROLE P5, DR1)
    #
    #  Read-only: none of it is stored on the role (FACTS §8). Each part is
    #  read with the product's own chooser so it cannot disagree with what
    #  happens when an offer is made: the letter `offer._pick_template`, the
    #  signer `_pb_country_signer`, checks / documents `lines_for(company)`,
    #  the pre-joining list as `_lay_out_prejoin` lays it out.
    # =====================================================================
    def _prejoin_names(self, company, probe):
        Tpl = self.env['pb.hiring.prejoin.template'].sudo()
        rows = Tpl.search([('company_id', '=', company.id)])
        if rows:
            titles = rows.mapped('title')
        elif (not self.env['ir.config_parameter'].sudo().get_param(
                'pb_hiring.prejoin_laid.%s' % company.id)
              and not Tpl.with_context(active_test=False).search_count([('company_id', '=', company.id)])):
            # no list yet: the offer lays the starting list out (`_lay_out_prejoin`)
            from .seed_translations import WORDS
            lang = self.env.lang
            titles = [WORDS[title][0 if lang == 'vi_VN' else 1]
                      if lang in ('vi_VN', 'id_ID') else title
                      for _, _, title, _, _ in DEFAULT_PREJOIN]
        else:
            titles = []
        manager = probe.reporting_manager_id
        short = manager.name if manager and manager.name else \
            _('the hiring manager')
        joiner = _("the new joiner")
        return [(t or '').replace('{manager}', short).replace('{name}', joiner)
                for t in titles]

    def _sign_ready(self, company):
        """Is online signing ready for this company? The offer's e-sign press
        is DocuSign's (`docusign.action_prepare_esign` replaces the Documenso
        path without `super()`, FACTS §8): its connection must exist and pass
        its own `_ready()` (enabled and checked) — the same check that press
        makes."""
        conn = self.env['pb.hiring.connection'].sudo()._for_company(
            'docusign', company)
        if not conn:
            return False
        try:
            conn._ready()
        except UserError:
            return False
        return True

    def _after_links(self, country):
        """Where each part is set — existing screens only, and only where the
        person may change it (talent lead)."""
        links = {}
        for key, xmlid, model in (
                ('letter', 'pb_lifecycle.action_letter_template',
                 'pb.letter.template'),
                ('checks', 'pb_hiring.action_pb_hiring_bgv_template',
                 'pb.hiring.bgv.template'),
                ('documents', 'pb_hiring.action_pb_hiring_doc_template',
                 'pb.hiring.doc.template')):
            if self.env.ref(xmlid, raise_if_not_found=False) and \
                    model in self.env and self.env[model].has_access('write'):
                links[key] = {'xmlid': xmlid}
        links['signer'] = {'setup': 'countries', 'country_id': country.id or False}
        links['prejoin'] = {'setup': 'prejoin'}
        return links

    @api.model
    def after_offer(self, role_id=False, vals=None):
        """What happens after the offer, for the role (or a company + country
        from `vals` before the first save). Saves nothing."""
        self._gate()
        Model = self.env['pb.hiring.requisition']
        if as_id(role_id):
            probe = self._role(role_id).sudo()
            company = probe.company_id or self.env.company
        else:
            vals = vals if isinstance(vals, dict) else {}
            company = self.env.company
            country = self.env['res.country'].browse(
                as_id(vals.get('country_id'))).exists()
            probe = Model.sudo().new({'company_id': company.id,
                                      'country_id': country.id or False})
        country = probe.country_id or company.country_id
        letter = self.env['pb.hiring.offer'].sudo()._pick_template(probe)
        signer = probe._pb_country_signer()
        checks = self.env['pb.hiring.bgv.template'].lines_for(company)
        docs = self.env['pb.hiring.doc.template'].lines_for(company)
        when = dict(DOCREQ_TRIGGERS).get(
            text(self.env, P_DOCREQ_TRIGGER, 'on_check_clear'), '')
        prejoin = self._prejoin_names(company, probe)
        out = {
            'ok': True,
            'country': country.name or '',
            'letter': {'name': letter.name or ''} if letter else False,
            'signer': {'name': signer.name or ''} if signer else False,
            'checks': {'n': len(checks),
                       'required_n': len(checks.filtered('required')),
                       'names': checks[:AFTER_NAMES].mapped('name')},
            'documents': {'n': len(docs),
                          'names': docs[:AFTER_NAMES].mapped('name'),
                          'when_label': _(when) if when else ''},
            'prejoin': {'n': len(prejoin), 'names': prejoin[:AFTER_NAMES]},
            'sign': {'ready': self._sign_ready(company)},
        }
        if self._hiring()._can_write():
            out['links'] = self._after_links(country)
        return out

    # =====================================================================
    #  Check and open
    # =====================================================================
    def _signoff_words(self, req):
        rec = req.sudo()
        path = req.pb_signoff_path
        if req.request_state != 'none':
            return _("The request: %s", req._request_chip()[0])
        if path == 'ask':
            return _("Ask %s for the request", rec.requested_by_id.name or '')
        if path == 'figures':
            return _("You send the request in yourself")
        if path == 'agreed':
            return _("Agreed by %(who)s on %(when)s",
                     who=rec.pb_outside_agreed_by_id.name or '',
                     when=self._day(req.pb_outside_agreed_on))
        if path == 'none':
            return _("No sign-off needed: a replacement")
        return ''

    def _checks(self, req):
        """`{rows, next, can_open}`. The server decides; the screen draws."""
        rec = req.sudo()
        rows = []

        def row(kind, title, line, step, field=''):
            rows.append({'kind': kind, 'title': title, 'line': line or '',
                         'step': step, 'field': field})

        # OPENROLE P6: an open, filled or closed role is a summary — nothing
        # here blocks, and its request is shown as it stands.
        live = self._mode(req) != 'setup'
        if not (req.title or '').strip() or not req.department_id:
            row('bad', _("Name the role and its department"), '', 'role',
                'title')
        paused = self._pause_sentence(req.company_id, req.department_id, req)
        if paused:
            row('warn' if live else 'bad', _("Hiring is paused here"), paused,
                'role', 'department_id')
        path = req.pb_signoff_path
        missing = set()
        if req.request_state == 'none' and not live:
            if not path:
                row('bad', _("Choose who agrees the cost"),
                    _("Pick one of the four ways on step 2."), 'signoff',
                    'pb_signoff_path')
            elif path == 'figures':
                for key, _ok, words in req._request_checklist():
                    if key == 'rounds' or not words:
                        continue        # rounds: made at Open until P3
                    missing.add(key)
                    step, field = CHECKLIST_STEP.get(key, ('role', ''))
                    row('bad', _("Add %s", req._join_words(words)),
                        _("Needed to send the request in."), step, field)
            elif path == 'agreed':
                if not rec.pb_outside_agreed_by_id:
                    row('bad', _("Say who agreed it"), '', 'signoff',
                        'pb_outside_agreed_by_id')
                if not req.pb_outside_agreed_on:
                    row('bad', _("Say when it was agreed"), '', 'signoff',
                        'pb_outside_agreed_on')
            elif path == 'none' and req.role_type not in REPLACEMENT_TYPES:
                row('bad', _("No sign-off is only for replacements"),
                    _("A new seat needs sign-off. Pick another way."),
                    'signoff', 'pb_signoff_path')
            elif path == 'ask':
                hm = rec.requested_by_id
                if not hm:
                    row('bad', _("Choose the hiring manager to ask"), '',
                        'signoff', 'requested_by_id')
                elif hm.company_id and hm.company_id != req.company_id:
                    row('bad', _("%s works for another company", hm.name),
                        _("Ask somebody in this role's company."), 'signoff',
                        'requested_by_id')
                elif not _email_of(hm.user_id, hm):
                    row('bad', _("%s has no work email", hm.name),
                        _("Add it to their employee record, or ask someone "
                          "else."), 'signoff', 'requested_by_id')
        if not req.country_id and 'role' not in missing:
            row('warn', _("No country yet"),
                _("The country decides who recruits and the usual stages."),
                'role', 'country_id')
        if not req.recruiter_id:
            row('warn', _("Nobody recruits it yet"),
                _("Choose a recruiter on step 3."), 'team', 'recruiter_id')
        if req.budget_status == 'over' and req.budget_cost:
            cur = rec.budget_currency_id or rec.currency_id
            names = ', '.join(sorted(set(req._budget_people().mapped('name'))))
            row('warn', _("Over budget by %s",
                          req._money(rec.budget_over_by, cur)),
                _("%s will be told. Nothing is blocked.", names) if names
                else _("Nobody is named to be told yet. Nothing is blocked."),
                'signoff', 'budget_cost')
        rule = req._pb_country_rule()
        if not self._lead_of(rule):
            where = (rec.country_id or rec.company_id.country_id).name \
                or rec.company_id.name or ''
            row('warn', _("No talent lead set for %s", where),
                _("Name one in Hiring set-up, under Countries."), 'team', '')
            rows[-1]['setup'] = 'countries'
            rows[-1]['country_id'] = (rec.country_id or rec.company_id.country_id).id
        bad_steps = {r['step'] for r in rows if r['kind'] == 'bad'}
        if 'role' not in bad_steps:
            seats = req.headcount or 1
            row('ok', _("%(title)s · %(n)s to hire", title=req.title or '',
                        n=seats),
                ' · '.join(x for x in (rec.department_id.name,
                                       rec._pb_where_words()) if x), 'role')
        if live:
            row('ok', _("The request: %s", req._request_chip()[0]), '',
                'signoff')
        elif 'signoff' not in bad_steps and (path or req.request_state != 'none'):
            row('ok', self._signoff_words(req), '', 'signoff')
        if 'team' not in bad_steps and rec.recruiter_id:
            row('ok', _("%s recruits", rec.recruiter_id.name),
                _("%s is the hiring manager", rec.requested_by_id.name)
                if rec.requested_by_id else '', 'team')
        # OPENROLE P2: the stages row (never blocks — a role always has some)
        n_stages = len(self._stage_rows().filtered('pb_always_on')) + \
            len(self._optional(rec.pb_visible_stage_ids))
        preset = rec.pb_stage_preset_id
        row('ok', _("Stages: %(name)s · %(n)s stages", name=preset.name,
                    n=n_stages) if preset else
            _("Stages: %s stages", n_stages), '', 'stages')
        # OPENROLE P3: the interviews row — never a blocker; a round with
        # nobody on it is a quiet hint on the row, not a problem.
        title, line = self._interviews_row(req)
        row('ok', title, line, 'interviews')
        # OPENROLE P4: the advert and the application form — never blockers
        row('ok', self._advert_row(req), '', 'advert')
        row('ok', self._form_row(req), '', 'form')
        # OPENROLE P5: where it goes — never a blocker
        row('ok', self._places_row(req), '', 'places')
        order = {'bad': 0, 'warn': 1, 'ok': 2}
        rows.sort(key=lambda r: order[r['kind']])
        if live:
            return {'rows': rows, 'next': [], 'can_open': False}
        return {'rows': rows, 'next': self._next_lines(req),
                'can_open': not any(r['kind'] == 'bad' for r in rows)}

    def _will_be_agreed(self, req, fast=None):
        if req.request_state == 'agreed':
            return True
        if req.request_state != 'none':
            return False
        path = req.pb_signoff_path
        if path == 'none':
            return True
        if path == 'agreed':
            return bool(self._hiring()._can_write())
        if path == 'figures':
            return bool(self._route_is_fast(req.company_id, req)
                        if fast is None else fast)
        return False

    def _next_lines(self, req):
        """What Open will do, in order, with real names (handover §5)."""
        rec = req.sudo()
        lines = []
        fast = None
        if req.request_state == 'none':
            path = req.pb_signoff_path
            if path == 'ask' and rec.requested_by_id:
                lines.append(_("%s gets an email asking for the hiring "
                               "request.", rec.requested_by_id.name))
            elif path == 'figures':
                fast = self._route_is_fast(req.company_id, req)
                lines.append(
                    _("The request is sent in and agreed at once.") if fast
                    else _("The request is sent in for %s to agree.",
                           req._agree_holders_names()))
            elif path == 'agreed':
                lines.append(
                    _("The request is recorded as agreed.")
                    if self._hiring()._can_write() else
                    _("Each talent lead gets a to-do to confirm the "
                      "sign-off."))
            elif path == 'none':
                lines.append(_("The request is recorded as agreed. No "
                               "sign-off is needed."))
        lines.append(
            _("The role opens on the Hiring board. %s recruits it.",
              rec.recruiter_id.name) if rec.recruiter_id
            else _("The role opens on the Hiring board."))
        lines += self._advert_lines(req)        # OPENROLE P4 §3.3
        state = self._place_state(req)          # OPENROLE P5 §4.3
        lines += self._place_lines(req, state)
        lead = self._lead_of(req._pb_country_rule())
        if lead and lead != rec.recruiter_id and lead != self.env.user:
            lines.append(_("%s, the talent lead, is told.", lead.name))
        if state[4]:
            lines.append(_("You can add candidates from the role."))
        else:
            lines.append(_("You can add candidates and publish it from the "
                           "role."))
        if advisory(self.env):
            lines.append(_("Offers do not wait for sign-off in this company."))
        elif not self._will_be_agreed(req, fast):
            lines.append(_("An offer cannot be sent until the request is "
                           "agreed."))
        return lines

    @api.model
    def checks(self, role_id):
        self._gate()
        return self._checks(self._role(role_id))

    def _mark_agreed(self, req, note):
        """The smallest seam that leaves the request agreed: the sanctioned
        status write (fires `request_agreed` once, hooks_p8) and the agreed
        reaction (stamp, standard note, recruiter's mail). R7: never a plain
        write of `request_state`."""
        if req.request_state == 'agreed':
            return False
        req._request_write('agreed')
        req._after_approval_transition('agreed')
        req._log_role(note)
        return True

    def _todo_quiet_aware(self, req, user, summary, note):
        """One to-do; the "you have a to-do" email only while hiring emails
        are on (handover §4)."""
        if not user or user.share or not user.active:
            return False
        Activity = self.env['mail.activity'].sudo()
        if Activity.search_count([('res_model', '=', req._name),
                                  ('res_id', '=', req.id),
                                  ('user_id', '=', user.id),
                                  ('summary', '=', summary)]):
            return False
        target = req.sudo()
        if not flag(self.env, P_NOTIFY_MAIL):
            target = target.with_context(mail_activity_quick_update=True)
        target.activity_schedule(
            'mail.mail_activity_data_todo', summary=summary, note=note,
            user_id=user.id, date_deadline=fields.Date.context_today(req))
        return True

    def _ensure_round(self, req):
        """The fallback (P1, kept by P3 §4.3): a request sent in names at
        least one interview round. Steps made on step 5 are rounds already,
        so nothing is added then; with none, one step per round column the
        role shows, through `_pb_round_step` (which reuses a round's step)."""
        if req.sudo().step_ids:
            return
        from .hiring_common import ROUND_KEYS
        keys = [s.pb_key for s in req.sudo().pb_visible_stage_ids
                if s.pb_key in ROUND_KEYS] or ['discussion_1']
        for key in keys:
            try:
                req._pb_round_step(key)
            except UserError:
                continue
        if not req.sudo().step_ids:
            self.env['pb.hiring.step'].sudo().create({
                'requisition_id': req.id, 'name': _('Interview'),
                'kind': 'interview', 'sequence': 10})

    def _act_on_signoff(self, req):
        path = req.pb_signoff_path
        rec = req.sudo()
        me = self.env.user.name or ''
        if path == 'ask':
            req._ask(rec.requested_by_id, req.ask_message or '',
                     req.remind_every_days or 2)
        elif path == 'figures':
            self._ensure_round(req)
            req._request_send_in()
        elif path == 'none':
            self._mark_agreed(req, _(
                "No sign-off needed: a replacement. Recorded by %s.", me))
        elif path == 'agreed':
            who = rec.pb_outside_agreed_by_id.name or ''
            when = self._day(req.pb_outside_agreed_on)
            if self._hiring()._can_write():
                self._mark_agreed(req, _(
                    "Already agreed by %(who)s on %(when)s. Recorded by "
                    "%(by)s.", who=who, when=when, by=me))
            else:
                req._log_role(_(
                    "Already agreed by %(who)s on %(when)s. Recorded by "
                    "%(by)s; a talent lead confirms it.", who=who, when=when,
                    by=me))
                summary = _("Confirm the sign-off recorded for %s",
                            req.title or '')
                note = _(
                    "%(by)s recorded that %(who)s agreed this role on "
                    "%(when)s. Open the role in Hiring and press Confirm the "
                    "sign-off.", by=me, who=who, when=when)
                for lead in req._talent_leads():
                    self._todo_quiet_aware(req, lead, summary, note)

    @api.model
    def open(self, role_id):
        """Act on the sign-off choice, then open the role for candidates.
        Runs once: a role already open answers ok and repeats nothing."""
        self._gate()
        req = self._role(role_id, 'write')
        if req.state == 'open':
            return {'ok': True, 'id': req.id, 'name': req.name,
                    'title': req.title, 'next': [], 'already': True,
                    'request_label': req._request_chip()[0]}
        if req.state != 'setup':
            return {'ok': False, 'moved': True, 'id': req.id}
        checks = self._checks(req)
        if not checks['can_open']:
            return {'ok': False, 'checks': checks}
        refused = self._none_refused(req.pb_signoff_path, req.role_type) \
            if req.request_state == 'none' else None
        if refused:
            return dict(refused, checks=checks)
        lines = checks['next']
        # OPENROLE P5 (§4.3): the plan is read BEFORE anything moves
        planned = self._place_state(req)[4]
        kinds = set(planned.mapped('kind'))
        publishing = False
        held = self.env.cr.cache.setdefault(QUIET_REFERRALS, set())
        try:
            with self.env.cr.savepoint():
                if req.request_state == 'none':
                    self._act_on_signoff(req)
                # OPENROLE P4 (§3.3): a written draft becomes the advert in
                # use BEFORE the role opens, so the job is made with its words
                # and referrals open (where they open by themselves) in
                # `_on_opened` — once, with the rest of the opening.
                self._make_advert_final(req)
                # P5 addendum item 1: referrals left out of the plan are
                # never opened by the opening itself (so nobody is emailed).
                if 'referral' not in kinds:
                    held.add(req.id)
                if 'careers' in kinds:
                    # `publish_for` opens the role itself (FACTS §7.1)
                    publishing = True
                    self.env['pb.hiring.posting'].publish_for(req.id)
                    publishing = False
                else:
                    req._open_for_candidates()
                self._settle_places(req, planned)
        except AccessError:
            raise
        except (UserError, ValidationError) as err:
            if publishing:
                # the whole opening is rolled back: never half-open (§4.3)
                return {'ok': False, 'step': 'places', 'field': '',
                        'message': _("It could not be put on the careers page, "
                                     "so nothing was opened: %s", str(err)),
                        'checks': self._checks(req)}
            return {'ok': False, 'step': 'check', 'field': '',
                    'message': str(err), 'checks': self._checks(req)}
        finally:
            held.discard(req.id)
        return {'ok': True, 'id': req.id, 'name': req.name,
                'title': req.title, 'next': lines,
                'places': self._places_done(req, planned),     # OPENROLE P5
                'request_label': req._request_chip()[0]}

    @api.model
    def confirm_agreed(self, role_id):
        """A talent lead confirms a sign-off a recruiter recorded as agreed
        outside the system."""
        self._gate()
        if not self._hiring()._can_write():
            raise AccessError(_(
                "Confirming a sign-off is for the talent lead."))
        req = self._role(role_id, 'write')
        if req.pb_signoff_path != 'agreed' or req.request_state != 'none':
            return {'ok': True, 'changed': False,
                    'request_label': req._request_chip()[0]}
        rec = req.sudo()
        if not rec.pb_outside_agreed_by_id or not req.pb_outside_agreed_on:
            return self._refusal('signoff', 'pb_outside_agreed_by_id', _(
                "Say who agreed it and when before confirming."))
        self._mark_agreed(req, _(
            "Sign-off confirmed by %(by)s: agreed by %(who)s on %(when)s.",
            by=self.env.user.name or '', who=rec.pb_outside_agreed_by_id.name,
            when=self._day(req.pb_outside_agreed_on)))
        summary = _("Confirm the sign-off recorded for %s", req.title or '')
        todos = self.env['mail.activity'].sudo().search([
            ('res_model', '=', req._name), ('res_id', '=', req.id),
            ('summary', '=', summary)])
        if todos:
            todos.action_feedback(feedback=_("Confirmed."))
        return {'ok': True, 'changed': True,
                'request_label': req._request_chip()[0]}

    @api.model
    def discard(self, role_id):
        """Cancel a clean draft: closed with a note, never deleted."""
        self._gate()
        req = self._role(role_id, 'write')
        if not self._clean_draft(req):
            return {'ok': False, 'message': _(
                "This role has moved on, so its set-up cannot be cancelled "
                "here. Close it from its own page.")}
        req.action_close(note=_("Set-up was cancelled."))
        return {'ok': True}

    # =====================================================================
    #  Request mode (OPENROLE P6b)
    #
    #  A team head (may raise, may not recruit) gets the same screen in four
    #  steps: The role · What it will cost · Interviews · Check and send. The
    #  answers stay in the browser until "Send the request" (no role exists
    #  before that — the board, its counts and every other reader of roles
    #  are untouched; a stored "being written" flag would have needed a seam
    #  in each of them). `send_request` then calls the old wizard's own verb,
    #  `pb.hiring._act_create`, so what happens to the request afterwards —
    #  its state, the recruiter from the country rule, the notice told once,
    #  the job's fields — is exactly what the wizard produced (test 9). Only
    #  the discussions go through the studio's one seam for rounds
    #  (`_pb_round_step`), with the interviewer as the round's panel.
    # =====================================================================
    def _request_options(self):
        """Every allowed company's default, even before its first rate."""
        options = self._options(request_mode=True)
        return {key: options[key] for key in
                ('departments', 'countries', 'role_types', 'currencies', 'money')}

    def _request_blank(self):
        self._raise_gate()
        company = self.env.company
        me = self._my_employee(company)
        mine = self.env['hr.department'].sudo().search([
            ('manager_id', '=', me.id),
            ('company_id', 'in', self._company_ids())]) if me else False
        role_company = mine.company_id if mine and len(mine) == 1 else company
        currency = self.env['pb.hiring.money'].hiring_currency(role_company)
        role = {
            'id': False, 'name': '', 'title': '',
            # the part of the business they run, when it is only one
            'department_id': mine.id if mine and len(mine) == 1 else False,
            'country_id': company.country_id.id or False, 'location': '',
            'pb_reach': 'one', 'pb_reach_country_ids': [],
            'headcount': 1, 'role_type': 'new_role',
            'reporting_manager_id': me.id or False, 'pb_role_level': '',
            'requirements': '', 'budget_cost': 0.0,
            'currency_id': currency.id,
            'pb_target_close_date': False, 'pb_assignment': False,
            'state': 'setup', 'request_state': 'none',
        }
        people = {'reporting_manager_id': self._person(me.sudo())} if me else {}
        out, rounds, files, _refused = self._request_read(role)
        dept_company, dept = self._request_company(out or {})
        return {
            'ok': True, 'mode': 'request', 'role': role, 'people': people,
            'options': self._request_options(), 'me': self._me(company),
            'can_template': False, 'team': {'paused': ''},
            'steps': list(REQUEST_STEPS),
            'locks': {step: self._edit_rule(None, step, 'request')
                      for step in STEPS},
            'files': {'jd': False, 'assignment': False},
            'rounds_max': REQUEST_ROUNDS,
            'checks': self._request_rows(out or {}, rounds or [], files or {},
                                         dept_company, dept),
            'status': {'state': 'setup', 'request_state': 'none',
                       'request_label': ''},
            'stamp': False, 'today': str(fields.Date.context_today(self)),
            'currency': self._currency(currency),
        }

    def _request_company(self, out):
        dept = self.env['hr.department'].sudo().browse(
            out.get('department_id') or 0).exists()
        return (dept.company_id if dept else False) or self.env.company, dept

    def _request_read(self, vals):
        """(values, rounds, files, refusal): only the old wizard's fields
        (`REQUEST_FIELD_STEP`, test 4), typed and checked as the studio
        checks them; up to three discussions; which files are attached."""
        vals = vals if isinstance(vals, dict) else {}
        out, refused = self._clean({k: vals[k] for k in REQUEST_FIELD_STEP
                                    if k in vals})
        if refused:
            refused['step'] = REQUEST_FIELD_STEP.get(refused.get('field'),
                                                     refused['step'])
            return None, None, None, refused
        company, dept = self._request_company(out)
        Emp = self.env['hr.employee'].sudo().with_context(active_test=False)
        manager = Emp.browse(out.get('reporting_manager_id') or 0).exists()
        if manager and dept and manager.company_id \
                and manager.company_id != company:
            # the old wizard's own rule and words (`journey._act_create`)
            return None, None, None, self._refusal(
                'role', 'reporting_manager_id',
                _('Choose a reporting manager in this company.'))
        raw = vals.get('interviews')
        raw = raw if isinstance(raw, (list, tuple)) else []
        rounds = []
        for index, row in enumerate(raw[:REQUEST_ROUNDS]):
            if not isinstance(row, dict):
                continue
            eid = as_id(row.get('employee_id'))
            focus = str(row.get('focus') or '').strip()[:FOCUS_LIMIT]
            if not eid and not focus:
                continue
            emp = Emp.browse(eid).exists() if eid else Emp
            field = 'iv_person_%s' % index
            if eid and not emp:
                return None, None, None, self._refusal('interviews', field, _(
                    "That person is no longer available. Pick another."))
            if emp and not emp.active:
                return None, None, None, self._refusal('interviews', field, _(
                    "%s is no longer with the company. Pick someone else.",
                    emp.name))
            if emp and dept and emp.company_id != company:
                return None, None, None, self._refusal('interviews', field, _(
                    "%s works for another company. Choose someone in this "
                    "role's company.", emp.name))
            rounds.append({'index': index, 'employee': emp, 'focus': focus})
        files = {kind: bool(str(vals.get(kind + '_filename') or '').strip())
                 for kind in ('jd', 'assignment')}
        if not out.get('pb_assignment'):
            files['assignment'] = False
        return out, rounds, files, None

    def _request_rows(self, out, rounds, files, company, dept):
        """`{rows, next, can_send}` for request mode — the wizard's required
        answers (minus two of its three discussions), each on its step."""
        rows = []

        def row(kind, title, step, field='', line='', message=''):
            rows.append({'kind': kind, 'title': title, 'line': line,
                         'step': step, 'field': field,
                         'message': message or title})

        title = (out.get('title') or '').strip()
        if not title:
            row('bad', _("Give the role a name."), 'role', 'title')
        if not dept:
            row('bad', _("Choose the department."), 'role', 'department_id')
        if not out.get('country_id'):
            row('bad', _("Choose the country."), 'role', 'country_id')
        paused = self._pause_sentence(company, dept) if dept else ''
        if paused:
            row('bad', _("Hiring is paused here"), 'role', 'department_id',
                line=paused, message=paused)
        # OPENROLE P8 (D1): "Send the request" also sends it in, so every
        # answer the send-in checklist (`_request_checklist`) demands is asked
        # here, on its step — where the role is based was the only one the
        # old wizard let through.
        if out.get('pb_reach', 'one') == 'one' and not (out.get('location') or '').strip():
            row('bad', _("Say where the role is based."), 'role', 'location')
        if not out.get('reporting_manager_id'):
            row('bad', _("Say who they will report to."), 'role',
                'reporting_manager_id')
        if not (out.get('pb_role_level') or '').strip():
            row('bad', _("Add the level."), 'role', 'pb_role_level')
        if not (out.get('requirements') or '').strip() and not files.get('jd'):
            row('bad', _("Say what the person needs to be able to do."),
                'role', 'requirements',
                line=_("Or attach a job description file."))
        if not (out.get('budget_cost') or 0.0) > 0:
            row('bad', _("Add the expected yearly cost."), 'signoff',
                'budget_cost')
        if not out.get('currency_id'):
            row('bad', _("Choose the currency."), 'signoff', 'currency_id')
        if not out.get('pb_target_close_date'):
            row('bad', _("Say when the person is needed by."), 'signoff',
                'pb_target_close_date')
        whole = [rd for rd in rounds if rd['employee'] and rd['focus']]
        if not whole:
            row('bad', _("Name at least one interviewer and what they look "
                         "for."), 'interviews', 'iv_person_0')
        for rd in rounds:
            if not (rd['employee'] and rd['focus']):
                row('warn', _("Discussion %s needs an interviewer and what "
                              "they look for. Until then it is left out.",
                              rd['index'] + 1), 'interviews',
                    'iv_%s_%s' % ('focus' if rd['employee'] else 'person',
                                  rd['index']))
        # over budget: told, never blocked (the product's own sums)
        Model = self.env['pb.hiring.requisition']
        cur = self.env['res.currency'].browse(out.get('currency_id') or 0) \
            .exists() or self.env['pb.hiring.money'].hiring_currency(company)
        me = self._my_employee(company)
        rec = Model.new({
            'company_id': company.id, 'department_id': dept.id if dept else False,
            'currency_id': cur.id, 'budget_cost': out.get('budget_cost') or 0.0,
            'country_id': out.get('country_id') or False,
            'pb_reach': out.get('pb_reach', 'one'),
            'pb_reach_country_ids': out.get('pb_reach_country_ids', []),
            'requested_by_id': me.id or False, 'title': title})
        over_names = ''
        if dept and (out.get('budget_cost') or 0.0) > 0:
            status, remaining, budget_cur, _note = rec._read_budget()
            if status == 'over':
                try:
                    over_names = ', '.join(sorted(set(
                        rec._budget_people().mapped('name'))))
                except Exception:       # noqa: BLE001 — names, never a crash
                    over_names = ''
                over = rec._budget_over(remaining, budget_cur or cur)
                row('warn', _("Over budget by %s",
                              rec._money(over, budget_cur or cur)), 'signoff',
                    'budget_cost',
                    line=_("%s will be told. Nothing is blocked.", over_names)
                    if over_names else
                    _("Nobody is named to be told yet. Nothing is blocked."))
        bad_steps = {r['step'] for r in rows if r['kind'] == 'bad'}
        if 'role' not in bad_steps:
            row('ok', _("%(title)s · %(n)s to hire", title=title,
                        n=out.get('headcount') or 1), 'role',
                line=' · '.join(x for x in (
                    dept.name if dept else '',
                    rec._pb_where_words()) if x))
        if 'signoff' not in bad_steps:
            row('ok', _("Expected yearly cost: %s",
                        rec._money(out.get('budget_cost') or 0.0, cur)),
                'signoff', line=_("Needed by %s", self._day(
                    out.get('pb_target_close_date'))))
        if whole:
            row('ok', _("Interviews: %(n)s %(word)s", n=len(whole),
                        word=counted(len(whole), _("discussion"),
                                     _("discussions"))), 'interviews',
                line=', '.join(rd['employee'].name for rd in whole))
        order = {'bad': 0, 'warn': 1, 'ok': 2}
        rows.sort(key=lambda r: order[r['kind']])
        return {'rows': rows,
                'next': self._request_next(out, company, dept, over_names),
                'can_send': not any(r['kind'] == 'bad' for r in rows)}

    def _request_next(self, out, company, dept, over_names='', sent=None):
        """WHAT HAPPENS NEXT, in order and true to the code that runs: the
        country rule names the recruiter at once and `_notify_recruiters`
        tells them (when hiring emails are on); Send then sends it in
        (OPENROLE P8, D1) and the company's route agrees it. With `sent` (the
        request just made) the lines say what DID happen, read from it."""
        lines = []
        country = self.env['res.country'].browse(
            out.get('country_id') or 0).exists()
        rule = self._rule(company, country) if dept else False
        recruiter = rule.recruiter_id if rule else self.env['res.users']
        mail = flag(self.env, P_NOTIFY_MAIL)
        if recruiter and recruiter.id != self.env.uid:
            lines.append(
                _("%s recruits it and gets an email and a to-do about it.",
                  recruiter.name) if mail
                else _("%s recruits it.", recruiter.name))
        elif recruiter:
            lines.append(_("You recruit it."))
        else:
            lines.append(_("It waits on the Hiring board until the hiring "
                           "team names a recruiter."))
        lead = self._lead_of(rule)
        if mail and lead and lead != recruiter and lead != self.env.user:
            lines.append(_("%s, the talent lead, is told.", lead.name))
        if sent:
            # the sign-off sentence itself is the done card's line
            # (`_request_headline`), so it is not repeated here
            if over_names:
                lines.append(_("It is over budget, so %s were told.",
                               over_names))
            lines.append(_("Offers do not wait for sign-off in this company.")
                         if advisory(self.env) else
                         _("An offer cannot be sent until the request is "
                           "agreed."))
            return lines
        # OPENROLE P8 (D1): one press — Send the request also sends it in
        lines.append(_("Sending it is your agreement: it goes straight in "
                       "for sign-off."))
        if self._route_is_fast(company):
            lines.append(_("It is agreed as soon as it is sent in."))
        else:
            rec = self.env['pb.hiring.requisition'].new(
                {'company_id': company.id})
            # the product's own words for who agrees; an unsaved request has no
            # route seats yet, so its search by record id is skipped quietly
            with mute_logger('odoo.domains'):
                names = rec._agree_holders_names()
            lines.append(_("Once sent in, it waits for %s to agree.", names))
        if over_names:
            lines.append(_("It is over budget, so %s will be told when you "
                           "send it in.", over_names))
        lines.append(_("Offers do not wait for sign-off in this company.")
                     if advisory(self.env) else
                     _("An offer cannot be sent until the request is "
                       "agreed."))
        return lines

    @api.model
    def request_check(self, vals, step=False):
        """What the request still needs, and what will happen — saves
        nothing, makes nothing (tests 2, 3, 6). Leaving step 1 is refused
        while the role has no name, department or country (the old wizard's
        first step); every other gap is listed on Check and send."""
        self._raise_gate()
        out, rounds, files, refused = self._request_read(vals)
        if refused:
            return refused
        company, dept = self._request_company(out)
        checks = self._request_rows(out, rounds, files, company, dept)
        if step == 'role':
            first = next((r for r in checks['rows'] if r['kind'] == 'bad'
                          and r['step'] == 'role' and r['field'] in
                          ('title', 'department_id', 'country_id')), None)
            if first:
                return dict(self._refusal('role', first['field'],
                                          first['message']), checks=checks)
        return {'ok': True, 'checks': checks}

    def _request_twin(self, out, dept):
        """The same request sent a moment ago by the same person (a double
        press): it is answered, never made twice (test 10)."""
        me = self.env['hr.employee'].sudo().search(
            [('user_id', '=', self.env.uid)], limit=1)
        since = self.env.cr.now() - timedelta(seconds=REQUEST_TWIN_SECONDS)
        # sudo: the person's own requests of the last two minutes, by id only
        return self.env['pb.hiring.requisition'].sudo().search([
            ('create_uid', '=', self.env.uid),
            ('requested_by_id', '=', me.id or False),
            ('title', '=', (out.get('title') or '').strip()),
            ('department_id', '=', dept.id),
            ('country_id', '=', out.get('country_id') or False),
            ('pb_reach', '=', out.get('pb_reach', 'one')),
            ('headcount', '=', out.get('headcount') or 1),
            # OPENROLE P8 (D1): a request made here leaves already sent in
            ('state', '=', 'setup'),
            ('request_state', 'in', ('writing',) + SENT_STATES[:3]),
            ('create_date', '>=', since)], order='id desc').filtered(
                lambda r: set(r.pb_reach_country_ids.ids) == set(
                    out['pb_reach_country_ids'][0][2] if 'pb_reach_country_ids' in out else []))[:1]

    def _request_rounds(self, req, rounds):
        """The discussions, through the studio's one seam for rounds
        (`_pb_round_step`), written as the old wizard wrote them (name,
        order, who runs it, focus, interview) plus the interviewer as the
        round's panel (P3's field)."""
        Stage = self.env['hr.recruitment.stage']
        for rd in rounds:
            emp = rd['employee']
            if not (emp and rd['focus']):
                continue
            n = rd['index'] + 1
            key = 'discussion_%s' % n
            login = emp.user_id
            owner = login.id if login and not login.share \
                and req.company_id in login.company_ids else False
            # sudo: the request was just made by this person (the old wizard
            # wrote its steps as the person; a step carries no secret).
            rec = req.sudo()
            step = rec._pb_round_step(key) if Stage._pb_stage(key) else \
                self.env['pb.hiring.step'].sudo().create(
                    {'requisition_id': req.id, 'name': 'Discussion %s' % n})
            step.write({'name': 'Discussion %s' % n, 'sequence': n * 10,
                        'owner_id': owner, 'notes': rd['focus'],
                        'kind': 'interview',
                        'pb_panel_employee_ids': [(6, 0, emp.ids)]})

    @api.model
    def send_request(self, vals):
        """"Send the request": the role is made NOW, by the old wizard's own
        verb (`pb.hiring._act_create` — `_require_raise`, the caller as
        "asked for by", `_request_write('writing')`, the recruiter from the
        country rule and their notice, told once), then the discussions, then
        (OPENROLE P8, D1) it is sent in for sign-off by the request page's
        own "Send it in myself" verb — one press. Refused, with nothing made,
        while anything required is missing or sending in is refused."""
        self._raise_gate()
        out, rounds, files, refused = self._request_read(vals)
        if refused:
            return refused
        vals = vals if isinstance(vals, dict) else {}
        company, dept = self._request_company(out)
        checks = self._request_rows(out, rounds, files, company, dept)
        bad = next((r for r in checks['rows'] if r['kind'] == 'bad'), None)
        if bad:
            return dict(self._refusal(bad['step'], bad['field'],
                                      bad['message']), checks=checks)
        payload = {
            'title': (out.get('title') or '').strip(),
            'role_type': out.get('role_type') or 'new_role',
            'department_id': dept.id, 'headcount': out.get('headcount') or 1,
            'budget_cost': out.get('budget_cost') or 0.0,
            'location': out.get('location') or '',
            'requirements': out.get('requirements') or '',
            'country_id': out.get('country_id') or False,
            'pb_reach': out.get('pb_reach', 'one'),
            'pb_reach_country_ids': out['pb_reach_country_ids'][0][2] if 'pb_reach_country_ids' in out else [],
            'role_level': out.get('pb_role_level') or '',
            'assignment': bool(out.get('pb_assignment')),
            'target_close_date': out.get('pb_target_close_date') or False,
            'reporting_manager_id': out.get('reporting_manager_id') or False,
            'currency_id': out.get('currency_id') or False,
        }
        for kind, (step, field) in (('jd', ('role', 'pb_jd_file')),
                                    ('assignment', ('interviews',
                                                    'pb_assignment_file'))):
            if not files.get(kind):
                continue
            name, content, refused = self._file_checked(
                step, field, vals.get(kind + '_filename'),
                vals.get(kind + '_file'))
            if refused:
                return dict(refused, checks=checks)
            payload[kind + '_file'] = content.decode()
            payload[kind + '_filename'] = name
        twin = self._request_twin(out, dept)
        if twin:
            return {'ok': True, 'already': True, 'id': twin.id,
                    'name': twin.name, 'title': twin.title,
                    'next': self._request_next(out, company, dept, sent=twin),
                    'headline': self._request_headline(twin),
                    'request_label': twin._request_chip()[0]}
        Model = self.env['pb.hiring.requisition']
        try:
            with self.env.cr.savepoint():
                made = self._hiring()._act_create(payload)
                req = Model.browse(made['id'])
                self._request_rounds(req, rounds)
                # OPENROLE P8 (D1): one press — sent in through the SAME verb
                # as the request page's "Send it in myself" (`send_in` →
                # `_act_submit` → `_request_send_in`, its own gate and
                # checklist). A refusal there undoes everything above.
                self._request_send(req)
        except _NotSentIn as err:
            return dict(self._refusal('check', '', err.message), checks=checks)
        except AccessError:
            raise
        except (UserError, ValidationError, IntegrityError, ValueError,
                TypeError) as err:
            return self._error(err)
        req.invalidate_recordset()
        rec = req.sudo()
        # sudo: who was told about the cost, by name, for the done card only
        over = ', '.join(sorted(set(rec._budget_people().mapped('name')))) \
            if rec.budget_status == 'over' else ''
        return {'ok': True, 'id': req.id, 'name': req.name, 'title': req.title,
                'next': self._request_next(out, company, dept, over, sent=req),
                'headline': self._request_headline(req),
                'request_state': req.request_state,
                'request_label': req._request_chip()[0]}

    def _request_send(self, req):
        """Send the just-made request in, as its sender's own press does.
        Any refusal is raised as `_NotSentIn` so the savepoint around the
        whole Send rolls back: no request is left half-done."""
        try:
            self._hiring().act('send_in', {'requisition_id': req.id})
        except UserError as err:    # AccessError and ValidationError too
            message = str(err.args[0]) if err.args else ''
            raise _NotSentIn(message or _(
                "The request could not be sent in. Nothing was kept.")) from err

    def _request_headline(self, req):
        """The one true sentence for the done card, read from the request
        itself after it was sent in: agreed at once (the company's route
        needs no sign-off), or who it now waits for (the route's own words,
        `_agree_holders_names` — its open seats)."""
        # sudo: the route's open seats are read for a sentence, nothing else
        rec = req.sudo()
        if rec.request_state == 'agreed':
            return _("Agreed — no sign-off is needed for %s.",
                     rec.company_id.name or '')
        if rec.request_state in SENT_STATES:
            return _("Sent for sign-off to %s.", rec._agree_holders_names())
        return rec._request_chip()[0]
