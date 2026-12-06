# -*- coding: utf-8 -*-
"""SETTINGSFLOW P2 — the live facts a guided Settings step shows.

`pb.settings.step_facts(refs, hubs=None)` answers, in ONE call per page, a few
facts for each step of the main Settings or of a menu's own Settings page, and
(for the main Settings' "At a glance") which menus this reader may open.

The rules (ledger SF-R8), each of them deliberate:

  * **The reader's OWN rights.** No `sudo()` anywhere in this file. A fact the
    reader may not read is LEFT OUT (an `AccessError` drops that step's facts),
    never fetched on their behalf. The step still works without facts: its
    question, its lead line and its Open button.
  * **Cheap.** `search_count`, one `search(limit=1)`, or one field of the
    reader's company. Nothing that walks a table.
  * **True or absent.** A provider whose model is not installed here is skipped
    (`KeyError` from `self.env[model]`); a field this database does not have is
    skipped; nothing is guessed. An unknown ref is ignored.
  * **Amber only where the system already records a failure.** In P2 that is one
    thing: outgoing emails that failed in the last seven days.
  * **Never raises to the client.** One provider failing costs that step its
    facts and nothing else (each runs in its own savepoint).

Values are display strings, translated here (`self.env._`, so the white-label
seam rewrites the product's name for a tenant), and formatted.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, MissingError
from odoo.tools.misc import format_date, formatLang

_logger = logging.getLogger(__name__)

#: A bound on lists the caller controls.
_MAX_REFS = 80
_MAX_HUBS = 20

#: The only warning P2 shows: failed outgoing emails within this many days.
FAILED_MAIL_DAYS = 7

#: Expected failures of one provider: the reader may not read it, a record went,
#: or the model is not installed (`self.env[name]` raises KeyError).
_SKIP = (AccessError, MissingError, KeyError, ValueError)


class PbSettingsStepFacts(models.AbstractModel):
    _inherit = 'pb.settings'

    # ------------------------------------------------------------ the call
    @api.model
    def step_facts(self, refs=None, hubs=None):
        """`{"facts": {ref: [{label, value, tone?}]}, "hubs": {xmlid: bool}}`."""
        facts = {}
        for ref in (refs or [])[:_MAX_REFS]:
            if not isinstance(ref, str):
                continue
            method = _PROVIDERS.get(ref)
            if not method:
                continue
            try:
                with self.env.cr.savepoint():
                    rows = getattr(self, method)()
            except _SKIP:
                continue
            except Exception:                               # noqa: BLE001
                _logger.info('pb_settings: no facts for %s', ref, exc_info=True)
                continue
            rows = [row for row in (rows or []) if row]
            if rows:
                facts[ref] = rows
        return {'facts': facts, 'hubs': self._hubs_open(hubs)}

    # ------------------------------------------------------------ the menus
    def _hubs_open(self, xmlids):
        """`{xmlid: bool}` — may this reader open that menu?

        The left menu's own rule (`pb.sidebar.item._state_for`): an entry this
        person is not given, or is given locked, is not a door here either.
        A menu with no left-menu entry falls back to the action's own groups.
        """
        out = {}
        if not xmlids:
            return out
        Item = self.env['pb.sidebar.item'] if 'pb.sidebar.item' in self.env else None
        is_admin, user_groups = (Item._access_of(self.env.user) if Item is not None
                                 else (self.env.user.has_group('base.group_system'),
                                       self.env.user.all_group_ids))
        for xmlid in xmlids[:_MAX_HUBS]:
            if not isinstance(xmlid, str) or '.' not in xmlid:
                continue
            out[xmlid] = False
            try:
                action = self.env.ref(xmlid, raise_if_not_found=False)
                if not action or not action._name.startswith('ir.actions.'):
                    continue
                items = Item.search([('action_xmlid', '=', xmlid)]) if Item is not None else []
                if items:
                    out[xmlid] = any(
                        visible and not locked
                        for visible, locked in (Item._state_for(i, is_admin, user_groups) for i in items))
                else:
                    groups = action.group_ids if 'group_ids' in action._fields else action.browse()
                    out[xmlid] = is_admin or not groups or bool(groups & user_groups)
            except _SKIP:
                out[xmlid] = False
        return out

    # ------------------------------------------------------------ helpers
    def _row(self, label, value, tone=None):
        row = {'label': label, 'value': value if value not in (None, '') else False}
        if tone:
            row['tone'] = tone
        return row

    def _num(self, value):
        return formatLang(self.env, value, digits=0)

    def _count(self, model, domain=None):
        return self._num(self.env[model].search_count(domain or []))

    def _count_row(self, model, domain, label):
        """One counted row. The label comes LAST on purpose: the translation
        extractor reads a tuple that follows a `_()` call inside the same call
        as another message (it filled the catalogue with "state", "share" …)."""
        return self._row(label, self._count(model, domain))

    def _on_off(self, value):
        return self.env._('On') if value else self.env._('Off')

    def _param(self, key):
        """A system parameter, read with the reader's own rights (an
        administrator's): anybody else gets an AccessError, and the fact goes."""
        Param = self.env['ir.config_parameter']
        Param.browse().check_access('read')
        return Param.get_param(key)

    def _param_on(self, key, unset_on=True):
        raw = self._param(key)
        if raw in (None, False, ''):
            return unset_on
        return str(raw).strip().lower() not in ('0', 'false', 'off', 'no')

    def _maybe(self, fn):
        """One optional row: absent when the reader may not read it or it is not here."""
        try:
            with self.env.cr.savepoint():
                return fn()
        except _SKIP:
            return None
        except Exception:                                   # noqa: BLE001
            _logger.info('pb_settings: one optional fact skipped', exc_info=True)
            return None

    def _label(self, record, field):
        """The display label of a selection value."""
        selection = dict(record._fields[field]._description_selection(self.env))
        return selection.get(record[field]) or False

    # ======================================================= main Settings
    def _fact_org(self):
        return [self._count_row('res.company', None, self.env._('Companies')),
                self._maybe(lambda: self._count_row('pb.tenant', None, self.env._('Tenants')))]

    def _fact_company(self):
        company = self.env.company
        return [self._row(self.env._('Company'), company.name),
                self._row(self.env._('Country'), company.country_id.name),
                self._row(self.env._('Currency'), company.currency_id.name)]

    def _fact_payai_providers(self):
        Config = self.env['payroll.ai.config']
        config = Config.search([('is_active', '=', True), ('purpose', '=', 'insights')], limit=1)
        return [self._row(self.env._('In use'), self._label(config, 'provider_type') if config else False)]

    def _fact_group(self):
        def rates():
            rate = self.env['res.currency.rate'].search([], order='name desc', limit=1)
            return self._row(self.env._('Rates last updated'), format_date(self.env, rate.name) if rate else False)
        return [self._count_row('res.company', None, self.env._('Companies')),
                self._maybe(lambda: self._count_row('pb.group', None, self.env._('Groups'))),
                self._maybe(rates)]

    def _fact_nav(self):
        return [self._count_row('pb.sidebar.item', None, self.env._('Entries')),
                self._count_row('pb.sidebar.section', None, self.env._('Sections'))]

    def _fact_vendors(self):
        return [self._count_row('pb.vendor', None, self.env._('Vendors'))]

    def _fact_access(self):
        return [self._count_row('res.users', [('share', '=', False)], self.env._('People with a login')),
                self._maybe(lambda: self._count_row('pb.access.delegation', [('state', '=', 'active')], self.env._('Covers active now')))]

    def _fact_formula(self):
        return [self._count_row('hr.formula.config', [('state', '=', 'active')], self.env._('Pay schemes in use'))]

    def _fact_attendance_approvals(self):
        company = self.env.company
        return [self._row(self.env._('Pay reads approved weeks only'), self._on_off(company.pb_timesheet_payroll)),
                self._row(self.env._('Pay run waits for every week'), self._on_off(company.pb_timesheet_block_run))]

    def _fact_pay_run_review(self):
        raw = self._param('pb_payslip_review.net_change_pct')
        try:
            pct = float(raw) if raw not in (None, False, '') else 30.0
        except (TypeError, ValueError):
            pct = 30.0
        value = self.env._('Off') if pct <= 0 else '%s%%' % formatLang(self.env, pct, digits=0)
        return [self._row(self.env._('Take-home pay moves more than'), value)]

    def _fact_approvals(self):
        # The Approval Matrix's own notion of "in use": a live binding for this company.
        bindings = self.env['biz.approval.binding'].search(
            [('company_id', '=', self.env.company.id), ('active', '=', True)])
        return [self._row(self.env._('Processes with a route'), self._num(len(bindings.mapped('process_id'))))]

    def _fact_workflow_studio(self):
        return [self._count_row('pb.workflow', [('enabled', '=', True)], self.env._('Live workflows'))]

    def _fact_integrations(self):
        Connector = self.env['hr.integration.connector']
        rows = [self._count_row('hr.integration.connector', None, self.env._('Connections'))]
        if 'last_sync' in Connector._fields:
            last = Connector.search([('last_sync', '!=', False)], order='last_sync desc', limit=1)
            if last:
                rows.append(self._row(self.env._('Last fetch'), format_date(self.env, last.last_sync)))
        return rows

    def _fact_zoho_sso(self):
        return [self._row(self.env._('Sign in with Zoho'), self._on_off(self._param_on('pb_zoho_sso.enabled', False)))]

    def _fact_email(self):
        company = self.env.company
        # The field is the platform administrator's (groups=base.group_system):
        # anybody else gets an AccessError here and the step shows no facts.
        server = company.pb_outgoing_mail_server_id
        own = server and server.active
        rows = [self._row(self.env._('Sends with'),
                          (server.from_filter or server.name) if own else self.env._("Payobook's mail"))]
        since = fields.Datetime.now() - timedelta(days=FAILED_MAIL_DAYS)
        failed = self.env['mail.mail'].search_count([('state', '=', 'exception'), ('create_date', '>=', since)])
        if failed:
            rows.append(self._row(self.env._('Sending'),
                                  self.env._('%(count)s failed this week', count=self._num(failed)), 'warn'))
        return rows

    def _fact_guided_setup(self):
        return [self._count_row('pb.formula.blueprint', [('state', 'in', ('draft', 'editing'))], self.env._('Unfinished drafts'))]

    def _fact_about(self):
        plan = self._param('pb_tenancy.plan_name')
        return [self._row(self.env._('Plan'), plan.strip() if plan else False)]

    def _fact_branding(self):
        return [self._row(self.env._('Product name'), self._param('biz_debrand.brand_name') or False)]

    def _fact_form_builder(self):
        return [self._count_row('ir.model.fields', [('state', '=', 'manual')], self.env._('Your fields'))]

    def _fact_payai_can_act(self):
        company = self.env.company
        names = {'payai_tier_look': self.env._('Look'), 'payai_tier_prepare': self.env._('Prepare'),
                 'payai_tier_decide': self.env._('Decide')}
        tiers = [names[field] for field in ('payai_tier_look', 'payai_tier_prepare', 'payai_tier_decide')
                 if field in company._fields and company[field]]
        return [self._row(self.env._('PayAI may'), ' · '.join(tiers) if tiers else self.env._('Nothing yet'))]

    def _fact_demo_data(self):
        return [self._count_row('pb.demo.record', [('model_name', '=', 'hr.employee'), ('gone', '=', False)], self.env._('Demo people'))]

    # ====================================================== menu Settings
    # Home
    def _fact_comm_templates(self):
        return [self._count_row('pb.hr.comm.template', None, self.env._('Templates'))]

    def _fact_comm_responsibles(self):
        return [self._count_row('pb.hr.comm.default', [('user_id', '!=', False)], self.env._('Companies with a named person'))]

    def _fact_ask_hr(self):
        return [self._count_row('pb.ask.hr.ticket', [('state', 'in', ('new', 'with_hr'))], self.env._('Open questions'))]

    # Payroll
    def _fact_bank_layouts(self):
        return [self._count_row('pb.bank.file.layout', None, self.env._('Layouts'))]

    def _fact_statutory(self):
        return [self._maybe(lambda: self._count_row('vietnam.insurance.policy', None, self.env._('Insurance policies'))),
                self._maybe(lambda: self._count_row('hr.payroll.tax.table', [('state', '=', 'published')], self.env._('Tax tables')))]

    # People
    def _fact_jobs(self):
        return [self._count_row('hr.job', None, self.env._('Jobs'))]

    def _fact_pay_scales(self):
        return [self._count_row('pb.pay.scale', None, self.env._('Scales'))]

    def _fact_pay_bands(self):
        return [self._count_row('pb.pay.band', None, self.env._('Bands'))]

    def _fact_documents(self):
        return [self._count_row('pb.letter.template', None, self.env._('Letters'))]

    def _fact_journey_checklists(self):
        return [self._count_row('pb.journey.template', None, self.env._('Checklists'))]

    def _fact_journeys(self):
        return [self._count_row('pb.journey.case', [('state', '=', 'active')], self.env._('Running now'))]

    # Hiring
    def _fact_hiring_setup(self):
        Stage = self.env['hr.recruitment.stage']
        domain = [('pb_key', '!=', False)] if 'pb_key' in Stage._fields else []
        return [self._count_row('hr.recruitment.stage', domain, self.env._('Stages'))]

    def _fact_hiring_forms(self):
        return [self._count_row('pb.hiring.form', None, self.env._('Forms'))]

    def _fact_hiring_rules(self):
        return [self._count_row('pb.hiring.country.rule', None, self.env._('Countries'))]

    def _fact_hiring_criteria(self):
        return [self._count_row('pb.hiring.criterion', None, self.env._('Lines'))]

    def _fact_hiring_bgv_lines(self):
        return [self._count_row('pb.hiring.bgv.template', None, self.env._('Checks'))]

    def _fact_hiring_doc_lines(self):
        return [self._count_row('pb.hiring.doc.template', None, self.env._('Items'))]

    # Workforce
    def _fact_workforce_setup(self):
        return [self._count_row('hr.shift.template', None, self.env._('Shifts'))]

    def _fact_leave_kinds(self):
        return [self._count_row('hr.leave.type', None, self.env._('Kinds switched on'))]

    def _fact_attendance_connectors(self):
        return [self._count_row('pb.clock.connector', [('state', '=', 'connected')], self.env._('Connected clocks'))]

    def _fact_employee_self_service(self):
        company = self.env.company.id
        return [self._row(self.env._('Clock in'), self._on_off(self._param_on('pb_ess_workforce.portal_clock.%s' % company))),
                self._row(self.env._('Project time'), self._on_off(self._param_on('pb_me_project_time.enabled.%s' % company)))]

    def _fact_ot_ceilings(self):
        return [self._count_row('pb.ot.ceiling', None, self.env._('Rules'))]

    def _fact_attendance_policies(self):
        return [self._count_row('pb.attendance.policy', [('state', '=', 'active')], self.env._('Policies in use'))]

    # Expenses
    def _fact_trip_policies(self):
        return [self._count_row('pb.trip.policy', None, self.env._('Policies'))]

    def _fact_trip_categories(self):
        return [self._count_row('pb.trip.expense.category', None, self.env._('Categories'))]

    def _fact_claim_limits(self):
        return [self._count_row('pb.expense.allowance', None, self.env._('Limits'))]

    def _fact_claims_paid(self):
        setup = self.env['pb.expense.pay.setup'].search([('company_id', '=', self.env.company.id)], limit=1)
        return [self._row(self.env._('Approved claims are paid'), self._label(setup, 'paid_by'))] if setup else []

    # Insights, Compliance
    def _fact_report_definitions(self):
        return [self._count_row('pb.report.definition', None, self.env._('Saved reports'))]

    def _fact_young_worker(self):
        return [self._count_row('pb.young.worker.rule', None, self.env._('Rules'))]

    # Talent
    def _fact_goal_years(self):
        cycle = self.env['pb.goal.cycle'].search([('state', '=', 'open')], order='date_start desc', limit=1)
        return [self._row(self.env._('Current goal year'), cycle.name if cycle else False)]

    def _fact_goal_templates(self):
        return [self._count_row('pb.goal.template', None, self.env._('Templates'))]

    def _fact_review_forms(self):
        return [self._count_row('pb.review.form', None, self.env._('Forms'))]

    def _fact_voice_library(self):
        return [self._count_row('pb.voice.library', None, self.env._('Questions switched on'))]


#: ref -> provider method. Main Settings refs are category keys; menu refs are
#: `category/card`, a shortcut card's action xmlid, or a lens key. A ref with no
#: provider simply shows no facts (its words live in settings_studio.js).
_PROVIDERS = {
    # main Settings
    'org': '_fact_org',
    'company': '_fact_company',
    'payai_providers': '_fact_payai_providers',
    'group': '_fact_group',
    'nav': '_fact_nav',
    'vendors': '_fact_vendors',
    'access': '_fact_access',
    'formula': '_fact_formula',
    'attendance_approvals': '_fact_attendance_approvals',
    'pay_run_review': '_fact_pay_run_review',
    'approvals': '_fact_approvals',
    'workflow_studio': '_fact_workflow_studio',
    'integrations': '_fact_integrations',
    'zoho_sso': '_fact_zoho_sso',
    'email': '_fact_email',
    'guided_setup': '_fact_guided_setup',
    'about': '_fact_about',
    'branding': '_fact_branding',
    'form_builder': '_fact_form_builder',
    'payai_can_act': '_fact_payai_can_act',
    'demo_data': '_fact_demo_data',
    # Home
    'announcements/comm_templates': '_fact_comm_templates',
    'announcements/comm_responsibles': '_fact_comm_responsibles',
    'ask_hr/ask_hr': '_fact_ask_hr',
    # Payroll
    'bank_layouts/bank_layouts': '_fact_bank_layouts',
    'statutory/statutory': '_fact_statutory',
    # People
    'pb_org_structure.action_pb_org_jobs': '_fact_jobs',
    'pb_pay_scales.action_pb_pay_scales': '_fact_pay_scales',
    'pb_pay.action_pb_pay_band': '_fact_pay_bands',
    'documents/doc_studio': '_fact_documents',
    'pb_lifecycle.action_journey_template': '_fact_journey_checklists',
    'journeys/journeys': '_fact_journeys',
    # Hiring
    'hiring/hiring_setup': '_fact_hiring_setup',
    'hiring/hiring_forms': '_fact_hiring_forms',
    'hiring/hiring_rules': '_fact_hiring_rules',
    'hiring/hiring_criteria': '_fact_hiring_criteria',
    'hiring/hiring_bgv_lines': '_fact_hiring_bgv_lines',
    'hiring/hiring_doc_lines': '_fact_hiring_doc_lines',
    # Workforce
    'workforce_workspace/setup': '_fact_workforce_setup',
    'leave_kinds/leave_kinds': '_fact_leave_kinds',
    'attendance_connectors/attendance_connectors': '_fact_attendance_connectors',
    'employee_self_service/employee_self_service': '_fact_employee_self_service',
    'pb_hr_workforce.action_pb_ot_ceiling': '_fact_ot_ceilings',
    'attendance_calculation/policies': '_fact_attendance_policies',
    # Expenses
    'pb_business_trip.action_pb_trip_policy': '_fact_trip_policies',
    'pb_business_trip.action_pb_trip_expense_category': '_fact_trip_categories',
    'pb_expense_allowance.action_pb_expense_allowance': '_fact_claim_limits',
    'pb_expense_payroll.action_pb_expense_pay_setup': '_fact_claims_paid',
    # Insights, Compliance
    'report_builder': '_fact_report_definitions',
    'pb_young_worker.action_pb_young_worker_rule': '_fact_young_worker',
    # Talent
    'pb_goals.action_pb_goal_cycle': '_fact_goal_years',
    'pb_goals.action_pb_goal_template': '_fact_goal_templates',
    'reviews/review_forms': '_fact_review_forms',
    'voice/voice_library': '_fact_voice_library',
}
