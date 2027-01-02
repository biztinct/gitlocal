"""The administrator reviews a snapshot of the answers that still belong to this plan."""
from contextlib import contextmanager
import hashlib
import json
import logging

from psycopg2 import OperationalError

from odoo import api, fields, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date, format_datetime

from ..credentials import check_credentials
from ..released import answer_changed
from .packs import Pack, RuleSetPack, SchemeCalendar, SchemeHistory, TimeChecks, _text
from .pay_rows import PayMonthDates, PayTable
from .company_packs import LocalAnswer, OptionalValues, SiteBrand
from .question_editor import APPROVERS, LATE
from .roster_packs import RosterTable
from .time_packs import TimeAnswer
from .setting_adapters import ShiftPolicy, adapter_for

_logger = logging.getLogger(__name__)


class SettingSource(models.Model):
    _inherit = 'pb.settings.source'

    permission_user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)

    # The version belongs to an optional app. Remember the exact publication,
    # never infer an undo from matching values, dates or translated sentences.
    restored_overtime_id = fields.Integer(string='Restored overtime version', copy=False, index=True,
                                         groups='base.group_system')


class Requirement(models.Model):
    _name = 'pb.cs.requirement'
    _description = 'Set-up requirement'
    _rec_name = 'answer_id'

    answer_id = fields.Many2one('pb.cs.answer', required=True, index=True, ondelete='cascade')
    revision = fields.Integer(required=True)
    decision = fields.Selection([('accepted', 'Accepted'), ('rejected', 'Rejected'), ('updated', 'Setting updated'),
                                 ('pending', 'Waiting for approval')])
    applied_by = fields.Many2one('res.users', ondelete='restrict', copy=False)
    applied_at = fields.Datetime(copy=False)
    applied_by_client = fields.Boolean(copy=False)
    permission_user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)
    taken_back = fields.Char(copy=False)
    reviewed = fields.Json()  # May contain a settings read-back or matched people.
    accepted_correction = fields.Json(copy=False)  # Only the instructions changed at acceptance.
    correction_base = fields.Json(copy=False)  # Client value at acceptance, including an empty file-only answer.
    released_reviewed = fields.Boolean(copy=False)
    before = fields.Json()  # The prior setting cannot be reconstructed from answer history.
    records = fields.Json()
    fingerprint = fields.Char()
    request_ref = fields.Integer(index=True)
    refusal_revision = fields.Integer(copy=False)  # Answer revision when a refusal could not be copied.
    problem = fields.Text()
    save_failed = fields.Boolean()
    todo = fields.Selection([('new', 'Not started'), ('planned', 'Planned'), ('done', 'Done')], default='new')
    _one = models.Constraint('unique(answer_id, revision)', 'This answer has already been reviewed.')

    def _apply_refusal_to_revisions(self, *, persist=True):
        """Only write under the plan lock. Never override a newer decision."""
        self.ensure_one()
        answer = self.answer_id
        refused = self.accepted_correction or self.reviewed
        base = self.correction_base
        later = self.search([('answer_id', '=', answer.id), ('revision', '>', self.revision)],
                            order='revision')
        for row in later:
            if row.decision:
                return
            if row.accepted_correction and row.accepted_correction == refused:
                # After a lock conflict the request itself has already been
                # cleared. A carried copy still has the client's original value.
                base = base or row.correction_base
                if persist:
                    row.write(dict(accepted_correction=False, correction_base=False))
        if answer.revision <= self.revision:
            return
        current = later.filtered(lambda row: row.revision == answer.revision)
        if current.accepted_correction and current.accepted_correction != refused:
            return
        if self.refusal_revision and answer.revision > self.refusal_revision:
            # Clear the old correction, but leave newer client input as a draft.
            # Read-only views must also omit the copy until cleanup is saved.
            return self.browse() if not persist and current.accepted_correction else None
        if ((base and answer._same_value(answer.value, base=base))
                or (refused and answer._same_value(refused))):
            if not persist:
                return self
            return answer.plan_id._save_review(answer, current, dict(
                decision='rejected', request_ref=self.request_ref, fingerprint=False,
                accepted_correction=False, correction_base=False))

    def _finish_refusals(self, plan, by_revision, *, persist):
        # Older refusals can also have left an undecided copy behind.
        refusals = {}
        pending = self.filtered(lambda row: row.refusal_revision)
        for row in self.sorted('revision'):
            key = row.answer_id.id
            if row.decision:
                refusals.pop(key, None)
                if row.decision == 'rejected' and row.request_ref:
                    refusals[key] = row
            elif (row.accepted_correction and key in refusals
                    and row.accepted_correction == refusals[key].reviewed):
                pending |= refusals[key]
        if not pending:
            return
        if persist:
            plan._lock_for_change()
        for request in pending:
            current = request._apply_refusal_to_revisions(persist=persist)
            if current is not None:
                # Documents and read-only reviews must also hide the refused
                # correction, without changing any stored decisions.
                answer = request.answer_id
                by_revision[answer.id, answer.revision] = current
        if persist:
            pending.write({'refusal_revision': 0})


class Review(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _review_plan(self, changing=False, *, returning=False, checking=False):
        user = self.env.user
        external = user.share or not user.has_group('base.group_user')
        if external and not (checking and self._client_apply_on()):
            raise AccessError(self.env._('You cannot open this review.'))
        plan = self.sudo().with_context(active_test=True).search([('company_id', '=', self.env.company.id)], limit=1)
        if checking and not self.env.su and plan and plan.apply_user_id.id == user.id and plan._client_apply_on():
            # Recheck the chosen account under lock, even if it has just lost its role.
            return plan.with_context({'allowed_company_ids': self.env.company.ids, 'lang': self.env.lang})
        if external:
            raise AccessError(self.env._('You cannot open this review.'))
        if not user.has_group('base.group_system') and not (
                self._can_manage_plan() and (not changing or returning)):
            if (not plan or plan.mode != 'analyst' or plan.analyst_id.id != user.id
                    or (changing and not returning)):
                raise AccessError(self.env._('Only a platform administrator can update settings.'))
        if changing:
            if not plan or plan._is_live():
                raise UserError(self.env._('This company is already live. Make changes in Settings.'))
            plan._lock_for_change()
        return plan

    @api.model
    def _fingerprint(self, answer, payload, *, through_revision=None):
        files = answer.file_ids
        if through_revision is not None:
            # Files added after a decision are supporting notes. Keep checking
            # every file that was there when the administrator decided.
            files = files.filtered(lambda f: f.added_revision <= through_revision)
        data = [answer.question_id.id, payload, files.attachment_id.mapped('checksum')]
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    @api.model
    def _edit_fields(self, q):
        def options(items):
            return [{'key': key, 'label': self.env._(label)} for key, label in items]

        if q.shape == 'path':
            return [{'key': 'kind', 'label': self.env._('Step'), 'options': options(APPROVERS)},
                    {'key': 'name', 'label': self.env._('Name'), 'kinds': ['person', 'role']},
                    {'key': 'amount', 'label': self.env._('Amount'), 'kinds': ['amount']},
                    {'key': 'currency', 'label': self.env._('Currency'), 'kinds': ['amount']}]
        if q.editor == 'late':
            return [{'key': 'from', 'label': self.env._('From')}, {'key': 'to', 'label': self.env._('To')},
                    {'key': 'outcome', 'label': self.env._('What happens'), 'options': options(LATE)},
                    {'key': 'who', 'label': self.env._('Who'), 'options': [
                        {'key': key, 'label': label} for key, label in q._audiences().items()]}]
        return q._columns() if q.answer_hint or q.editor == 'shifts' else []

    @api.model
    def _setting_names(self):
        return {
            'WS-01': self.env._('Web address and sign-in'), 'WS-12': self.env._('Password reset message'),
            'WS-16': self.env._('What PayAI can do'), 'WS-19': self.env._('Staff roles'),
            'HI-01': self.env._('Hiring by country'), 'HI-13': self.env._('Who is told when a hiring request goes over budget'),
            'HI-16': self.env._('Before the first day'), 'OP-05': self.env._('Joining papers'),
            'OP-02': self.env._('Interview rules'), 'OP-07': self.env._('Agency waiting time'),
            'LE-01': self.env._('Training by country'), 'LE-09': self.env._('Course reminders'),
            'LE-10': self.env._('Certificate reminders'), 'LE-11': self.env._('Most required courses in one morning'),
            'LE-12': self.env._('Course feedback'), 'LE-13': self.env._('Training reports'),
            'LE-16': self.env._('Help in Payobook'), 'TA-05': self.env._('Review score'),
            'TA-06': self.env._('When staff see reviews'), 'TA-10': self.env._('Staff wall'),
            'CM-03': self.env._('Who answers staff questions'), 'IN-07': self.env._('Staff details from a sheet'),
            'WS-17': self.env._('Policy questions'), 'WS-21': self.env._('Suppliers'),
            'CO-01': self.env._('Registered name'), 'CO-02': self.env._('Registered address'),
            'CO-03': self.env._('Contact details'), 'CO-04': self.env._('Company logo'),
            'CO-05': self.env._('Branding'), 'CO-09': self.env._('Who sees what'),
            'PE-03': self.env._('Jobs and levels'), 'PE-04': self.env._('Cost centres'),
            'PE-15': self.env._('First-day note'),
            'EX-01': self.env._('Kinds of expense'), 'EX-02': self.env._('Yearly claim limits'),
            'EX-03': self.env._('Claims above the limit'), 'EX-04': self.env._('Receipts'),
            'EX-05': self.env._('Trip costs'), 'EX-06': self.env._('Daily travel allowance'),
            'EX-07': self.env._('How claims are paid'),
            'WF-01': self.env._('Shifts'),
            'WF-02': self.env._('Working weeks'), 'WF-04': self.env._('Who works what'),
            'WF-05': self.env._('Holidays'), 'WF-07': self.env._('Late rules'),
            'WF-12': self.env._('Overtime limits'), 'WF-13': self.env._('Overtime rules'),
            'WF-08': self.env._('Late rules by person'),
            'WF-24': self.env._('Self-service'), 'WF-30': self.env._('Workforce menu'),
            'LV-01': self.env._('Leave by country'), 'LV-02': self.env._('Kinds of leave'),
            'PY-19': self.env._('Tax year start'), 'AT-06': self.env._('Normal days'),
            'PY-04': self.env._('Payroll calendar'),
            'PY-03': self.env._('Closing day'), 'PY-12': self.env._('Pay change alert'),
            'OP-16': self.env._('Accounts in another name'),
            'PY-02': self.env._('Pay day'), 'AT-05': self.env._('Hours for pay'),
            'AR-03': self.env._('Who approves'), 'AR-04': self.env._('Cover for approvers'),
        }

    @api.model
    def _pay_link(self, question):
        key = question.bank_key
        pack = adapter_for(self.env, question)
        if isinstance(pack, Pack):
            if pack.name == 'tax_year_start':
                return pack.implementer_link()
            link = pack.link()
            if not pack.can_open(self.env.company) or not self.env.ref(link['action'], False):
                link['action'] = False
            return link
        if key in ('PY-23', 'NS-20', 'PY-27'):
            return dict(action=False, label=self.env._('Note for your team'), context={})
        actions = {
            'PY-01': 'pb_blueprint.action_pb_blueprint',
            'PY-04': 'pb_comp_ben.action_pb_paycal',
            'PY-11': 'pb_retro.action_pb_retro_board',
            'PY-21': 'pb_fund_payments.action_pb_fund_payments_board',
            'PY-22': 'pb_govt_reports.action_pb_filing_flow',
            'PY-24': 'pb_pay.action_pb_pay',
            'PY-25': 'pb_pay_scales.action_pb_pay_scales',
            'PY-26': 'pb_pay.action_pb_pay_review',
            'PY-30': 'pb_loans.action_pb_loans_board',
        }
        if key in ('PY-16', 'PY-17', 'PY-18'):
            action = 'pb_pay_delivery.action_pb_bank_layouts'
        elif key in ('PY-19', 'PY-20', 'OP-17', 'OP-18', 'OP-19'):
            action = 'pb_statutory.action_pb_statutory'
        elif key in ('PY-28', 'OP-23'):
            action = 'pb_payroll_templates.action_templates'
        elif key in ('PY-13', 'NS-12', 'OP-20'):
            action = 'pb_formula_studio.action_pb_mapping_studio'
        else:
            action = actions.get(key, 'pb_formula_studio.action_pb_formula_studio')
        context = {}
        direct = False
        # Never open a new scheme or select the first of several for a scheme-specific task.
        if key in ('AT-06', 'PY-05', 'PY-06', 'PY-07', 'PY-08', 'PY-09', 'PY-10',
                   'PY-13', 'PY-14', 'PY-15', 'PY-29', 'NS-12', 'OP-20', 'OP-21', 'OP-22'):
            try:
                if 'hr.formula.config' in self.env:
                    domain = [('company_id', '=', self.env.company.id), ('state', '!=', 'archived'),
                              ('parent_branch_id', '=', False)]
                    if key == 'PY-29':
                        domain.append(('cycle_type', '=', 'full_final'))
                    if key in ('PY-06', 'PY-07', 'PY-08', 'PY-09', 'OP-21') and 'pb.formula.blueprint' in self.env:
                        drafts = self.env['pb.formula.blueprint'].search([
                            ('company_id', '=', self.env.company.id), ('config_id.state', '=', 'draft'),
                            ('config_id.parent_branch_id', '=', False)], limit=2)
                        if len(drafts) == 1:
                            action = 'pb_blueprint.action_pb_blueprint'
                            context = dict(config_id=drafts.config_id.id, mode='edit', step='test' if key == 'OP-21' else 'rules')
                            if key != 'OP-21':
                                context['rules_tab'] = 'components'
                    else:
                        configs = self.env['hr.formula.config'].search(domain, limit=2)
                        if len(configs) == 1:
                            if key == 'AT-06':
                                direct = configs.action_application_source_settings()
                            elif key in ('PY-13', 'NS-12', 'OP-20'):
                                context = dict(pb_config=configs.id)
                            else:
                                context = dict(config_id=configs.id)
                                if key in ('PY-14', 'PY-15'):
                                    context['pbfs_open_payslip'] = True
            except AccessError:
                return dict(action=False, label=question.name, context={})
        destination = self.env.ref(action, False)
        if not destination:
            return dict(action=False, label=question.name, context={})
        return dict(action=action, label=direct['name'] if direct else destination.sudo().name,
                    context=context, direct=direct)

    @api.model
    def _company_link(self, question):
        key = question.bank_key
        actions = {
            'CO-07': 'pb_group.action_pb_group', 'CO-09': 'pb_group.action_pb_group',
            'CO-08': 'pb_group.action_pb_exchange_rates', 'CO-10': 'pb_group.action_pb_grouping_studio',
            'PE-01': 'pb_updates.action_pb_updates_desk', 'PE-02': 'base.action_res_company_form',
            'PE-03': 'pb_org_structure.action_pb_org_jobs', 'PE-04': 'pb_org_structure.action_pb_org_jobs',
            'PE-05': 'pb_orgchart.action_pb_orgchart', 'PE-06': 'pb_updates.action_pb_updates_desk',
            'PE-07': 'pb_form_studio.action_pb_form_library', 'PE-09': 'pb_form_studio.action_pb_form_library',
            'PE-08': 'pb_form_studio_portal.action_page_builder', 'PE-10': 'pb_employee_vault.action_document_category',
            'PE-11': 'pb_doc_studio.action_pb_doc_studio', 'PE-12': 'pb_doc_studio.action_pb_doc_studio',
            'PE-13': 'pb_lifecycle.action_journey_template', 'PE-14': 'pb_lifecycle.action_journey_template',
            'PE-16': 'pb_assets.action_pb_asset_category', 'PE-17': 'pb_contracts.action_pb_contracts',
            'PE-18': 'pb_contract_rules.action_pb_contract_rule', 'PE-19': 'pb_probation.action_pb_probation_policy',
            'PE-20': 'pb_probation.action_pb_probation_policy', 'PE-21': 'pb_offboarding.action_pb_notice_policy',
            'PE-22': 'pb_comp_ben.action_pb_benefit_plan', 'PE-23': 'pb_zoho_bridge.action_zoho_event_rule',
            'PE-24': 'pb_org_structure.action_pb_org_jobs', 'PE-25': 'pb_workseg.action_pb_assignments',
            'PE-26': 'pb_training.action_pb_training_board', 'NS-03': 'pb_workforce_setup.action_setup_studio',
            'NS-02': 'base.action_res_company_form',
        }
        action = actions.get(key)
        target = self.env.ref(action, False) if action else False
        if not target:
            return dict(action=False, label=self.env._('Note for your team'), context={})
        model = target.sudo().res_model if target._name == 'ir.actions.act_window' else None
        allowed = self.env.user.has_group('base.group_system')
        if allowed and model:
            allowed = model in self.env and self.env['ir.model.access'].check(model, 'read', raise_exception=False)
        if allowed:
            try:
                if key in ('PE-07', 'PE-09'):
                    allowed = 'pb.form.studio' in self.env and self.env['pb.form.studio']._pbfs_is_admin()
                elif key in ('PE-11', 'PE-12'):
                    allowed = 'pb.letter.template' in self.env and self.env['pb.letter.template'].has_access('write')
                elif key in ('PE-01', 'PE-06'):
                    allowed = 'pb.updates.desk' in self.env and self.env['pb.updates.desk']._can_write()
                elif key == 'PE-25':
                    allowed = 'pb.assignments' in self.env and self.env['pb.assignments']._can_read()
            except AccessError:
                allowed = False
        if not allowed:
            return dict(action=False, label=self.env._('Ask someone who can change this setting to check it.'), context={})
        context = {'NS-03': {'pb_wfs_step': 'holidays'}, 'PE-24': {'pb_focus': 'pause'}}.get(key, {})
        labels = {'PE-02': self.env._('Companies › Employee location defaults'),
                  'PE-24': self.env._('Job structure › Hiring pause'),
                  'NS-03': self.env._('Workforce setup › Holidays')}
        return dict(action=action, label=labels.get(key) or target.sudo().name, context=context)

    @api.model
    def _stage_eight_areas(self):
        return self.env['pb.cs.area'].browse([self.env.ref('pb_client_setup.area_' + code).id
                                              for code in ('plat', 'connected', 'hire', 'learn', 'talent')])

    @api.model
    def _manual_link(self, q):
        key = q.bank_key or ''
        action, label, context = 'pb_settings.action_pb_settings_hub', self.env._('Settings'), {}
        if key in ('WS-01', 'WS-02', 'WS-03', 'WS-04', 'WS-05', 'WS-06'):
            action, label = False, self.env._('The Payobook team does this.')
        elif key in ('WS-24', 'WS-25', 'OP-24', 'IN-16'):
            action = False
            label = self.env._('Open the list and choose Columns.') if key == 'WS-24' else self.env._('For review only')
        elif key in ('WS-07', 'IN-06', 'IN-07'):
            action = 'pb_updates.action_pb_updates_desk'
        elif key == 'WS-13':
            action = 'pb_tenancy.action_support_access'
        elif key in ('WS-14', 'WS-15', 'WS-16'):
            context = {'pb_lens': {'WS-14': 'demo_data', 'WS-15': 'payai_providers', 'WS-16': 'payai_can_act'}[key]}
        elif key in ('WS-17', 'CM-10', 'CM-01', 'CM-02', 'CM-03'):
            action = 'pb_home_hub.action_pb_home_hub'
            context = {'pb_lens': 'policies' if key in ('WS-17', 'CM-10') else 'workspace_settings'}
            label = self.env._('Home › Policies') if context['pb_lens'] == 'policies' else self.env._('Home › Settings')
        elif key in ('WS-21', 'WS-22'):
            action = 'pb_vendor_access.action_pb_vendors_board'
        elif key == 'WS-23':
            action = 'pb_audit.action_pb_audit'
        elif key in ('CM-04', 'CM-05'):
            action = 'pb_hiring.action_shared_calendar'
        elif key in ('CM-06', 'CM-07', 'CM-08'):
            action = 'pb_lifecycle.action_pb_workflow_studio'
        elif key == 'CM-09':
            action = 'pb_conduct.action_pb_conduct_board'
        elif key in ('IN-01', 'IN-02'):
            action = 'pb_integrations.action_pb_integrations'
        elif key in ('IN-03', 'IN-04', 'IN-05'):
            context = {'pb_lens': 'integrations'}
        elif key in ('IN-08', 'IN-09', 'NS-21'):
            action = 'pb_insights_hub.action_pb_insights_hub'
        elif key == 'IN-10':
            context = {'pb_lens': 'pay_run_review'}
        elif key == 'IN-11':
            action, context = 'pb_people_hub.action_pb_people_hub', {'pb_lens': 'plan'}
            label = self.env._('Plan')
        elif key in ('IN-12', 'IN-13', 'IN-14'):
            action = 'pb_decision_room.action_pb_decision_room'
        elif key == 'IN-15':
            action = 'pb_pay_delivery.action_pb_bank_layouts'
        elif key in ('NS-13', 'NS-16', 'NS-17', 'NS-22', 'NS-23', 'NS-24', 'NS-26', 'NS-27', 'NS-28', 'NS-31'):
            label = self.env._('Settings › Need a setting not shown above?')
        elif key.startswith('LV-'):
            action, label = 'pb_leave_setup.action_pb_leave_set_up', self.env._('Workforce › Leave set-up')
            step = 'rules'
            if key in ('LV-03', 'LV-04'):
                step = 'kinds'
            elif key in ('LV-14', 'LV-15'):
                step = 'approve'
            elif key in ('LV-05', 'LV-06', 'LV-07', 'LV-08', 'LV-09', 'LV-13'):
                step = 'allowance'
            elif key == 'LV-18':
                step = 'holidays'
            context = {'pb_ls_step': step}
        elif key.startswith('AR-') or key in ('HI-19', 'OP-11'):
            action, label = 'pb_approval_config.action_pb_approval_matrix', self.env._('Settings › Approvals')
        elif key.startswith('PY-') or key in ('AT-06', 'NS-12', 'NS-20', 'OP-16', 'OP-17', 'OP-18',
                                               'OP-19', 'OP-20', 'OP-21', 'OP-22', 'OP-23'):
            return self._pay_link(q)
        elif key in ('WS-18', 'WS-19', 'WS-20', 'LE-08'):
            action, label = 'biz_access.action_pb_access_board', self.env._('Settings › Roles')
        elif key == 'WF-03':
            action, label = 'pb_shift_patterns.action_pb_shift_patterns', self.env._('Shift patterns')
        elif key in ('WF-06', 'WF-20', 'WF-29'):
            action, label = 'pb_workforce_setup.action_setup_studio', self.env._('Workforce')
            context = {'pb_wfs_step': 'live' if key == 'WF-29' else 'rules'}
        elif key in ('WF-21', 'WF-22', 'WF-23', 'OP-14', 'OP-15'):
            action, label = 'pb_clock.action_pb_clock_lens', self.env._('Time clocks')
        elif key in ('WF-26', 'OP-13'):
            action, label = 'pb_schedule.action_pb_schedule', self.env._('Schedule')
        elif key == 'WF-27':
            action, label = 'pb_young_worker.action_pb_young_worker_rule', self.env._('Young worker rules')
        elif key in ('AT-07', 'AT-08'):
            action, label = 'pb_attendance_flow.action_pb_attendance_rule', self.env._('Attendance Rules')
        elif key.startswith('AT-') or key in ('WF-13', 'WF-14', 'WF-16', 'WF-17', 'WF-18', 'WF-19'):
            label, context = self.env._('Settings › Overtime rules'), {'pb_lens': 'work_overtime'}
        elif key.startswith(('PE-', 'CO-')) or key in ('NS-02', 'NS-03'):
            return self._company_link(q)
        elif key == 'EX-08':
            action, label = 'pb_approval_config.action_pb_approval_matrix', self.env._('Settings › Approvals')
        elif key in ('NS-09', 'NS-10'):
            action, label = 'hr_expense.action_hr_expense_configuration', self.env._('Expense settings')
        elif key.startswith('EX-'):
            action, context = 'pb_expenses_hub.action_pb_expenses_hub', {'pb_lens': 'workspace_settings'}
            label = self.env._('Expenses › Settings')
            if key == 'EX-06':
                label = self.env._('Expenses › Settings › Per-diem policies')
                if not self.env.user.has_group('hr.group_hr_manager'):
                    return dict(action=False, label=label, context={}, reason=self.env._(
                        'Ask an HR manager to check the daily travel allowance.'))
            elif not self.env.user.has_group('base.group_system'):
                return dict(action=False, label=label, context={}, reason=self.env._(
                    'Ask an administrator for this company to check this answer.'))
        elif key == 'HI-01':
            action = 'pb_hiring.action_pb_hiring_countries'
        elif key == 'TA-10':
            action, context = 'pb_home_hub.action_pb_home_hub', {'pb_lens': 'coming_up'}
            label = self.env._('Publishing calendar › Editorial calendar › Settings')
        elif key == 'LE-16':
            action, context = 'pb_learn.action_learn_hub', {'pb_lens': 'settings'}
            label = self.env._('Help in Payobook')
        elif key.startswith('HI-') or key in ('NS-11', 'OP-01', 'OP-02', 'OP-03', 'OP-04', 'OP-05', 'OP-06', 'OP-07', 'OP-08'):
            action, context = 'pb_hiring.action_pb_hiring_hub', {'pb_lens': 'workspace_settings'}
            label = self.env._('Hiring › Settings')
        elif key.startswith('LE-') or key in ('NS-18', 'NS-29', 'OP-09', 'OP-10', 'OP-12'):
            action, context = 'pb_learning_hub.action_pb_learning_hub', {'pb_lens': 'workspace_settings'}
            label = self.env._('Learning › Settings')
        elif key.startswith('TA-'):
            action = {'TA-01': 'pb_goals.action_pb_goal_cycle', 'TA-02': 'pb_goals.action_pb_goal_template',
                      'TA-03': 'pb_goals.action_pb_goal_band', 'TA-07': 'pb_pip.action_pb_pip_template',
                      'TA-08': 'pb_voice.action_pb_voice_library', 'TA-09': 'pb_rnr.action_pb_company_value'}.get(key)
            if not action:
                action, context = 'pb_talent_hub.action_pb_talent_hub', {'pb_lens': 'workspace_settings'}
                label = self.env._('Talent › Settings')
        elif key in ('WS-08', 'WS-09', 'NS-15'):
            context = {'pb_lens': 'zoho_sso'}
        elif key in ('WS-10', 'WS-11', 'WS-12', 'NS-14'):
            context = {'pb_lens': 'email'}
        if action:
            target = self.env.ref(action, raise_if_not_found=False)
            if not target:
                action = False
            elif label == self.env._('Settings') and action != 'pb_settings.action_pb_settings_hub':
                label = target.sudo().name
        return {'action': action, 'label': label, 'context': context}

    @api.model
    def _unavailable_approval_answers(self, plan):
        """Only the administrator review can see these. Keep normal plan counts unchanged."""
        answers = plan.env['pb.cs.answer']
        if not self.env.user.has_group('base.group_system'):
            return answers, answers
        answers = answers.search([
            ('plan_id', '=', plan.id), ('question_id.process_key', '!=', False),
            ('question_id.retired_into', '=', False), ('question_id.hidden_from_client', '=', False)])
        inactive = answers.question_id._unavailable_paths()
        history = answers.filtered(lambda a: a.question_id in inactive)
        if not history:
            return history, history
        published = plan.env['pb.cs.requirement'].search([
            ('answer_id', 'in', history.ids), ('decision', '=', 'updated')])
        # Keep can expose a previous publication under the normal revision
        # guards. Other earlier revisions must never gain a new Undo.
        saved = published.filtered(lambda r: (
            r.answer_id.state == 'answered'
            and (r.before or {}).get('value') is not None
            and (r.revision == r.answer_id.revision or (r.answer_id.value or {}).get('mode') == 'keep')
        )).answer_id
        return saved, history - saved

    @api.model
    def _review_lines(self, plan, *, record_matches=True):
        if not plan:
            return [], []
        disconnected, _history = self._unavailable_approval_answers(plan)
        questions = plan._question_scope(plan.main_contact_id) | disconnected.question_id
        # The scoped plan has elevated access. Check the actual reviewer
        # before allowing any bookkeeping, including delayed refusal cleanup.
        can_record = record_matches and self.env.user.has_group('base.group_system') and not plan._is_live()
        rows, skipped = self._form_lines(plan, questions, include_undo=True, finish_refusals=can_record)
        known = plan._known_values()
        check_contact = plan.mode == 'client' and plan._client_apply_on()
        pending_edits = set()
        if check_contact:
            drafts = [a.id for r, a, _, pack in rows if r['kind'] == 'draft' and isinstance(pack, Pack)]
            if drafts:
                pending_edits = {(e.answer_id.id, e.base_revision) for e in plan.env['pb.cs.answer.edit'].search([
                    ('answer_id', 'in', drafts)])}
        for index, (row, answer, requirement, adapter) in enumerate(rows):
            row['usual_kept'] = answer.usual_kept
            row['usual_by_client'] = answer.usual_by_client
            if requirement.decision == 'updated' and requirement.applied_by_client:
                row['client_application'] = self._application_history(requirement)
            if answer.usual_route and answer.state == 'answered':
                # No-change routes are never candidates for publishing or Undo.
                route = adapter.current(plan.company_id)
                same = bool(route and route['version'] == answer.usual_route['version'])
                text = (_text(adapter.client_lines(route, plan.company_id)) if same else answer.usual_route['text'])
                row.update(text=text, summary=text, already=same, read_only=True, can_undo=False,
                           kind='updated' if same else 'draft', can_send_back=not same and not plan._is_live(),
                           pack=False if same else adapter.name, question_name=answer.question_id.name,
                           after_lines=[('', text)], confirmations=[],
                           blocked=False if same else self.env._('Changed since this answer'))
                continue
            if answer._start_created() and not answer._start_unchecked():
                row.update(kind='start_pack', read_only=True, blocked=self.env._('Created by the start pack'))
                continue
            if answer._start_unchecked():
                filename = answer.sheet_filename or answer.fill_upload_id.name
                row['source'] = (self.env._("%(name)s · From the client's Calendar file — the client has not checked this.", name=filename)
                                 if answer.fill_upload_id.kind == 'calendar' else
                                 self.env._("%(name)s · From the client's People file — the client has not checked this.", name=filename))
                if not isinstance(adapter, Pack):
                    row.update(read_only=True, needs_confirmation=True,
                               blocked=self.env._('Ask the client to confirm this answer first.'))
            if isinstance(adapter, Pack) and row['kind'] not in ('ask', 'rejected', 'manual'):
                if answer.released_current or requirement.released_reviewed:
                    original = answer.released_question_id or answer.question_id
                    row.update(pack=adapter.name, question_name=answer.question_id.name,
                               earlier_answer=True, earlier_title=original._released_title(),
                               link=dict(row['link'], action=False), read_only=True,
                               blocked=self.env._('Earlier answer'), can_undo=False,
                               can_send_back=row['kind'] == 'draft' and not plan._is_live(),
                               needs_confirmation=False, summary=row['text'])
                    continue
                if (check_contact and row['kind'] == 'draft'
                        and (row.get('needs_confirmation') or answer._staff_pack_pending()
                             or (answer.id, answer.revision) in pending_edits)):
                    row.update(pack=adapter.name, question_name=answer.question_id.name,
                               waiting_confirmation=True, read_only=True, can_send_back=False,
                               link=dict(row['link'], action=False), can_undo=False, already=False,
                               blocked=self.env._('Waiting for the contact to confirm'))
                    continue
                sentence = row['text']
                self._pack_review(row, answer, requirement, adapter)
                if row.get('holders_question') and row['holders_question'] not in questions.ids:
                    row.pop('holders_question')
                if answer in disconnected:
                    # Block new saves and examples. Undo has its own checks
                    # against the two snapshots, binding and published version.
                    # The client question is outside scope, so it has no working link.
                    row.update(question=False, blocked=self.env._('This kind of request is not switched on here.'))
                    continue
                if row['kind'] == 'draft' and (isinstance(adapter, LocalAnswer) or row.get('setup_form')
                                               or requirement.decision == 'accepted' or requirement.accepted_correction
                                               or row.get('comment_pending')):
                    # Returning a question changes no settings. Reviewers can
                    # ask for a correction even without the specialist role.
                    row['can_send_back'] = not plan._is_live()
                # Clear an old failed attempt only on an administrator's normal review.
                # Read-only examples must never write to the decision history.
                if row['blocked']:
                    if isinstance(adapter, LocalAnswer):
                        row['read_only'] = True
                    row.update(issue=row['blocked'], save_failed=False)
                    if can_record and not row.get('read_only') and requirement.save_failed:
                        plan._lock_for_change()
                        self._save_review(answer, requirement, {'problem': False})
                # A setting can start matching after confirmation, for example
                # when the administrator finishes a missing pay scheme.
                if (can_record and row['already'] and not row['blocked'] and not row.get('can_rematch')
                        and (requirement.decision or not (answer._review_words() or requirement.accepted_correction or row.get('earlier_correction')))
                        and requirement.decision in (False, 'accepted')):
                    plan._lock_for_change()
                    requirement = self._record_match(answer, requirement, adapter, row['value'])
                    rows[index] = (row, answer, requirement, adapter)
                    self._pack_review(row, answer, requirement, adapter)
                if answer._choice_words() or answer._converted_title():
                    row['text'] = sentence
                    for field in ('summary', 'short_summary'):
                        summary = row.get(field) or sentence
                        for extra in (answer._converted_title(), answer._choice_words()):
                            if extra and extra not in summary:
                                summary += '\n' + extra
                        row[field] = summary
            elif adapter and row['kind'] in ('draft', 'set'):
                row['before'] = known.get(answer.question_id.bank_key) or ''
        # Keep former answers in the unavailable notice. Never ask a missing
        # app for current settings, a comparison, or a way to apply the answer.
        unavailable = plan._unavailable_questions(plan._plan_questions())
        if unavailable and self.env.user.has_group('base.group_system'):
            for answer in plan.env['pb.cs.answer'].search([
                    ('plan_id', '=', plan.id), ('question_id', 'in', unavailable.ids)]):
                question = answer.question_id
                value = answer.value or {}
                words = '\n'.join(dict.fromkeys(filter(None, [
                    answer._client_note(), (answer.guided_input or {}).get('source_words'), value.get('words')])))
                pack = question._pack()
                text = (answer._earlier_answer() if answer.released_current else
                        answer._kept_sentence() or _text(pack.client_partial_lines(value)))
                text = '\n'.join(filter(None, [text, *answer.file_ids.mapped('name')]))
                if not (words or text):
                    continue
                status = pack.later(plan.company_id)['status']
                row = dict(id=answer.id, question=question.id, name=question.name, kind='unavailable',
                           status=status, blocked=status, read_only=True, can_send_back=False, can_undo=False,
                           link=False, text=text, words=words)
                rows.append((row, answer, plan.env['pb.cs.requirement'], None))
        return rows, skipped

    @api.model
    def _review_datetime(self, value):
        if not value:
            return ''
        display = format_datetime(self.env, value,
                                  tz=self.env.context.get('tz') or self.env.user.tz or 'UTC',
                                  dt_format='d MMMM y, h:mm a')
        # English uses lower-case am/pm in the guided review's date style.
        if (self.env.lang or '').startswith('en'):
            display = display.replace(' AM', ' am').replace(' PM', ' pm')
        return display

    @api.model
    def _pack_input(self, answer, requirement, pack):
        value = answer._guided_value(requirement)
        if requirement.accepted_correction and pack.name in ('week_people', 'late_groups'):
            # The roster validator takes names and resolved ids separately.
            return pack._client(value)
        return value

    @api.model
    def _pack_review(self, row, answer, requirement, pack):
        original = row['text']
        try:
            self._pack_review_details(row, answer, requirement, pack)
        except AccessError:
            row.update(read_only=True, blocked=self.env._('Ask someone who can change this setting to check it.'),
                       can_undo=False, undo_available=False, link=dict(row['link'], action=False),
                       needs_confirmation=False, after_lines=[('', row['text'])], summary=row['text'])
            for key in ('value', 'people_to_choose', 'can_rematch'):
                row.pop(key, None)
        if not row.get('corrected') and (sentence := answer._kept_sentence()):
            row.update(text=original, short_summary=sentence, summary=sentence, after_lines=[('', sentence)])

    @api.model
    def _pack_review_details(self, row, answer, requirement, pack):
        company = self.env.company
        if pack.name in ('approval_holders', 'approval_cover', 'approval_route'):
            pack.administrator = True
        if getattr(pack, 'own_rights', False):
            row['setup_form'] = True
        row.update(pack=pack.name, can_undo=False, already=False, blocked=False,
                   question_name=answer.question_id.name,
                   words=answer._review_words(),
                   answered_by=answer.answered_by.name or '',
                   answered_at=self._review_datetime(answer.write_date))
        row['link'] = dict(row['link'], action=False)
        reason = pack.review_access(company)
        if reason:
            submitted = row.pop('submitted_lines', [])
            row.update(blocked=reason, read_only=bool(row.get('correction')) or isinstance(pack, (TimeAnswer, SchemeCalendar))
                       or getattr(pack, 'own_rights', False),
                       undo_available=False, needs_confirmation=False,
                       after_lines=submitted or [('', row['text'])], summary=row['text'])
            return
        if row.get('setup_form'):
            # This pack belongs only to this review. Client answers and
            # reviewers without the owning role keep the plain names.
            pack.distinguish_people = self.env.user.has_group('base.group_system')
        if pack.name == 'tax_year_start':
            row['implementer_link'] = pack.implementer_link()
        saved = requirement.decision == 'updated'
        if (not saved and pack.name in ('week_people', 'late_groups') and requirement.reviewed
                and self.env.user.has_group('base.group_system') and not row.get('needs_confirmation')):
            row['can_rematch'] = any(r.get('people') for r in requirement.reviewed.get('rows', []))
        snapshot = pack.review_snapshot(requirement)
        if (isinstance(pack, PayMonthDates) and not saved and snapshot.get('kept_months')
                and not requirement.save_failed and requirement.revision == answer.revision):
            row['undone'] = pack.month_messages(snapshot['kept_months'], undone=True)
        if saved and not snapshot:
            # Historical saves have no safe undo snapshot. Keep their original
            # decision even if the old choice or leave kind is no longer offered.
            link = pack.review_link(company, None)
            if link.get('action') and self.env.ref(link['action'], raise_if_not_found=False) and pack.can_open(company):
                row['link'] = link
            row.update(issue='', undo_available=False, saved_at=self._review_datetime(requirement.write_date))
            return
        # A match recorded no write. Compare it on every visit, retaining
        # the historical binding for choices which are no longer offered.
        matched = pack.recorded_match(requirement)
        try:
            reviewed = requirement.reviewed if saved or pack.resolve_people else None
            if matched and reviewed:
                payload = reviewed
                if pack.name in ('week_people', 'late_groups'):
                    # Name a leaver before checking dates or previewing a new assignment.
                    pack.hidden(company, payload)
            elif saved:
                payload = pack.saved_payload(company, self._pack_input(answer, requirement, pack), reviewed)
            else:
                source = self._pack_input(answer, requirement, pack)
                payload = pack.review_payload(company, source, reviewed)
            info = pack.compare(company, payload)
            if matched:
                info['already'] = pack.match_equal(info['before'], payload)
                if info['already'] and pack.name == 'trip_cost_types':
                    info['already'] = pack.same_target(company, payload, requirement.records)
            if matched and not info['already']:
                saved, snapshot = False, {}
                if isinstance(pack, SchemeHistory):
                    # Keep the original scheme ID, but enforce draft-only saves.
                    pack.saved_match = False
                    pack.reopened_match = True
                row.update(kind='draft', matched_at_review=False)
                source = self._pack_input(answer, requirement, pack)
                payload = pack.review_payload(company, source, reviewed if pack.resolve_people else None)
                info = pack.compare(company, payload)
                row['text'] = _text(info['after_lines'])
            if saved and (snapshot.get('value') is not None or
                          (pack.name == 'week_people' and snapshot.get('already'))):
                info['blocked'] = pack.undo_blocked(company, payload)
        except AccessError:
            raise
        except UserError as exc:
            if matched:
                saved = False
                row.update(kind='draft', matched_at_review=False)
            # Rechecking a saved assignment as a new one would hide the
            # staff problem behind the start-date rule.
            if row.get('can_rematch') or ((saved or matched) and pack.name in ('week_people', 'late_groups')):
                reason = str(exc)
                if matched:
                    reason += ' ' + self.env._('Check the staff list in Workforce, then ask the client for an updated answer.')
                row.update(blocked=reason, undo_available=False)
                return
            problem = pack.invalid_review(company, self._pack_input(answer, requirement, pack))
            if problem:
                row.update(blocked=problem['reason'], link=problem['link'], undo_available=False)
            elif saved:
                row.update(issue='', undo_available=False, saved_at=self._review_datetime(requirement.write_date))
            else:
                row.update(blocked=self.env._('Ask the client to answer this question again.'),
                           needs_confirmation=True, issue='')
            return
        before = info['before']
        link = pack.review_link(company, payload)
        if link.get('action') and (not self.env.ref(link['action'], raise_if_not_found=False)
                                   or not pack.can_open(company, payload)):
            link['action'] = False
        row['link'] = link
        if 'revision_key' in info:
            row['revision_key'] = info['revision_key']
        blocked = info['blocked']
        if row.get('needs_confirmation') and not saved:
            blocked = self.env._('Ask the client to confirm this answer first.')
        elif not saved and not info['already'] and not blocked and self.env.user.has_group('base.group_system'):
            blocked = pack.save_access(company, payload)
            if blocked and (isinstance(pack, PayTable) or pack.name == 'other_name_account'):
                row['read_only'] = True

        def display(lines):
            if pack.name in ('approval_holders', 'approval_cover'):
                lines = pack.display_lines(lines)
            return _text(lines)

        if pack.name == 'late' and (answer.guided_input or {}).get('auto_bands'):
            added = pack.added_bands(payload, payload, answer.guided_input['auto_bands'])
            if added:
                info['after_lines'] = pack.lines(payload, company, added=added)
        row.update(value=payload, before=display(info['before_lines']), before_lines=info['before_lines'],
                   after_lines=info['after_lines'], summary=display(info['after_lines']), blocked=blocked,
                   undo_available=info.get('undo_available', before is not None), already=info['already'] and not saved)
        if row.get('needs_confirmation') and not saved:
            row['already'] = False
            return
        if pack.name == 'approval_route':
            row['name'] = answer.question_id.name
            row['money'] = pack._money()
            holders = self.env.ref('pb_client_setup.q_ar_03').sudo()
            if blocked and holders.name in blocked:
                row['holders_question'] = holders.id
        if not saved and pack.resolve_people and self.env.user.has_group('base.group_system'):
            row['people_to_choose'] = pack.unresolved(payload)
        if not saved and not info['already']:
            cells = pack.review_cells(company, before, payload)
            if cells:
                row['change_cells'] = cells
        if saved:
            row.update(current_lines=info['before_lines'], current_text=display(info['before_lines']))
        if saved and pack.name == 'overtime_rules' and not info['already']:
            message = self.env._('The overtime rules or shift finishing times have changed since this answer.')
            row.update(already=False, undo_blocked=message, issue=message, undo_available=False,
                       saved_at=self._review_datetime(requirement.write_date))
            return
        if saved and snapshot.get('already'):
            row.update(matched_at_review=True, already=info['already'], undo_available=False, issue='',
                       saved_at=self._review_datetime(requirement.write_date))
            if info['already']:
                row['text'] = self.env._('Already set this way')
        elif saved:
            previous = snapshot.get('value')
            undo_value, undo_ids, undo_snapshot = requirement.reviewed, requirement.records, snapshot
            current, hidden_scope = before, payload
            row['undo_blocked'] = pack.undo_issue(company, snapshot)
            if isinstance(pack, PayMonthDates) and previous and undo_value and not info['blocked']:
                undo_value, undo_ids, undo_snapshot, kept = pack.undo_scope(company, undo_value, undo_ids, snapshot)
                hidden_scope = undo_value
                current = pack.current(company, undo_value)
                if kept:
                    message = pack.month_messages(kept, saved=True)
                    if undo_ids:
                        row['month_notice'] = message
                    else:
                        row['undo_blocked'] = message
            row.update(can_undo=bool(self.env.user.has_group('base.group_system') and not self._is_live()
                                     and pack.can_restore(snapshot) and not row['undo_blocked']
                                     and requirement.reviewed and not info['blocked']
                                     and pack.equal(current, undo_value)
                                     and pack.matches_saved_hidden(company, hidden_scope, undo_snapshot)
                                     and pack.same_target(company, undo_value, undo_ids)),
                       saved_at=self._review_datetime(requirement.write_date))
            row['undo_available'] = pack.can_restore(snapshot)
            if row['can_undo']:
                row['undo_blocked'] = pack.save_access(company, undo_snapshot.get('value'), undo=True)
                if row['undo_blocked']:
                    row['can_undo'] = False
            if pack.name == 'job_levels' and previous is not None and snapshot.get('hidden'):
                row['before_lines'] = pack.before_lines(previous, snapshot['hidden'])
            elif isinstance(pack, RosterTable) and previous is not None:
                row['before_lines'] = pack.before_lines(company, payload, previous)
            else:
                row['before_lines'] = (pack.lines(previous, company) if previous is not None
                                       else snapshot.get('lines', []))
            row['before'] = display(row['before_lines'])
            row['value'] = requirement.reviewed or payload
            if requirement.reviewed:
                added = pack.added_bands(requirement.reviewed, requirement.reviewed,
                                         (answer.guided_input or {}).get('auto_bands'))
                saved_lines = (pack.lines(requirement.reviewed, company, added=added) if added
                               else pack.lines(requirement.reviewed, company))
                row['after_lines'] = saved_lines + pack.extra_lines(company, requirement.reviewed, snapshot)
                if isinstance(pack, TimeChecks):
                    # Use the prior snapshot for undo notes, even after the rates
                    # now match or the very first version has become active.
                    row['summary'] = display(row['after_lines'])
            row['read_back'] = row['after_lines'] if requirement.reviewed and snapshot else []
        elif info['already'] and not info['blocked'] and row['kind'] == 'draft' and not row.get('can_rematch'):
            if not requirement.decision and (row['words'] or requirement.accepted_correction or row.get('earlier_correction')):
                row['already'] = False
                if row['words']:
                    row['comment_pending'] = True
                    row['issue'] = self.env._('The client added a comment. Read it before you confirm.')
            else:
                row.update(kind='updated', text=self.env._('Already set this way'),
                           current_lines=info['before_lines'], current_text=display(info['before_lines']))
        elif row['blocked']:
            row['issue'] = row['blocked']
        if (saved and isinstance(pack, SchemeCalendar) and before is not None
                and not info['already'] and not blocked):
            row.update(calendar_changed=True, issue=self.env._('Changed since this answer'))
        display_before = snapshot.get('value') if saved and not snapshot.get('already') else before
        for key, values in (('before_lines', display_before), ('after_lines', row['value']), ('current_lines', before)):
            if values is not None and key in row:
                notes = pack.review_notes(values, row[key])
                if notes:
                    row['comparison_' + key] = row[key][:-len(notes)]
                    if key == 'after_lines':
                        row['change_notes'] = notes
        if pack.name in ('week_people', 'late_groups'):
            pack.align_review(row, company, payload, display_before, before)
        if row['can_undo']:
            row['confirmations'] = pack.undo_confirmation(snapshot, company)
        elif row['kind'] == 'draft' and not row['blocked']:
            row['confirmations'] = pack.confirmation(payload, company)
            if isinstance(pack, PayMonthDates):
                protected = pack.protected_months(company, payload, changes_only=bool(row.get('undone')))
                row['month_notice'] = pack.month_messages(protected)

    @api.model
    def _form_lines(self, plan, questions, *, include_undo=False, document=False, finish_refusals=False):
        questions = questions.sorted('sequence')
        answers = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id),
            ('question_id', 'in', questions.ids), ('state', 'in', ['answered', 'talk', 'skipped'])])
        saved = {a.question_id.id: a for a in answers}
        decisions = plan.env['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)])
        by_revision = {(r.answer_id.id, r.revision): r for r in decisions}
        if any(r.decision == 'rejected' and r.request_ref for r in decisions):
            decisions._finish_refusals(plan, by_revision, persist=finish_refusals)
        latest, earlier_corrections = {}, {}
        for decision in decisions.sorted('revision'):
            key = decision.answer_id.id
            if decision.fingerprint:
                latest[key] = decision
            if decision.decision:
                earlier_corrections.pop(key, None)
            if decision.released_reviewed and decision.accepted_correction and decision.decision != 'rejected':
                earlier_corrections[key] = decision
        undoable = {r.answer_id.id: r for r in decisions.sorted('revision')
                    if r.decision == 'updated' and (r.before or {}).get('value') is not None}
        proposed = {entry.accepted_id.id: entry for entry in plan.env['pb.cs.line'].search([
            ('plan_id', '=', plan.id), ('accepted_id', 'in', answers.ids)]) if entry.accepted_revision == entry.accepted_id.revision}
        labels = self._setting_names()
        inventory = None
        actions = {}
        lines, skipped = [], []
        for q in questions:
            answer = saved.get(q.id)
            if not answer:
                continue
            if answer.state == 'skipped':
                skipped.append(q.name)
                continue
            requirement = by_revision.get((answer.id, answer.revision), plan.env['pb.cs.requirement'])
            adapter = adapter_for(self.env, q)
            kept = (isinstance(adapter, Pack) and answer.state == 'answered'
                    and adapter.no_change(answer._guided_value(requirement)))
            kept_costs = document and kept and adapter.name == 'trip_cost_types'
            earlier = earlier_corrections.get(answer.id)
            kept_notice = (kept and include_undo and earlier and earlier.revision < answer.revision
                           and not requirement.decision)
            if document and answer.usual_route and answer.state != 'talk':
                continue
            if kept and not kept_costs and not answer.usual_route:
                # Keep cannot publish anything. Retain the existing Undo when
                # available, or show only the earlier correction for reference.
                if include_undo and answer.id in undoable:
                    requirement = undoable[answer.id]
                elif not kept_notice:
                    continue
            guided = isinstance(adapter, Pack)
            sheet = bool(answer.sheet_revision and answer.sheet_revision == answer.revision)
            imported = sheet or answer.id in proposed
            # Historical corrections are displayed verbatim, never applied.
            historical = guided and (answer.released_current or requirement.released_reviewed)
            correction = requirement.accepted_correction if historical else answer._plain_correction(requirement)
            payload = correction or answer.value or {}
            # The current answer determines what to show. The matching
            # decision supplies the saved status or the original request.
            corrected = bool(correction and requirement.revision == answer.revision)
            prior = latest.get(answer.id)
            if (prior and not guided and not requirement.decision
                    and prior.decision in ('updated', 'pending')
                    and prior.fingerprint == self._fingerprint(answer, payload, through_revision=prior.revision)):
                requirement = prior
            if isinstance(adapter, SchemeHistory):
                adapter.bind_history(requirement)
            status = self._review_kind(answer, requirement, adapter, payload)
            if imported and status == 'set' and requirement.decision != 'accepted':
                status = 'draft'
            submitted = []
            original_text = ''
            if kept_notice and answer.id not in undoable:
                status, sentence = 'manual', ''
            elif kept_costs:
                status, sentence = 'set', self.env._('No change')
            elif requirement.decision == 'updated' and not payload and answer.file_ids:
                sentence = ''  # The saved logo is the attachment itself.
            elif answer.released_current or requirement.released_reviewed:
                sentence = answer._earlier_answer(requirement.accepted_correction) or answer._earlier_answer()
                original_question = answer.released_question_id or q
                original_text = original_question._legacy_summary(answer.released_value or answer.value or {})
            elif answer._choice_words() and payload == answer.value:
                sentence = answer._answer_text()
            elif isinstance(adapter, SchemeCalendar) and requirement.decision == 'updated' and self.env.user.share:
                # A client can see the scheme recorded on this scoped answer,
                # without gaining payroll access or a settings link.
                sentence = adapter_for(plan.env, q).bind_history(requirement).preview(payload)
            elif (getattr(adapter, 'name', '') in ('joining_list', 'review_scores', 'review_date')
                  and adapter.review_access(self.env.company)):
                # Only format the submitted fields. A scoped plan can resolve
                # the year label without granting access to forms or settings.
                presenter = adapter_for(plan.env, q)
                try:
                    submitted = presenter.lines(payload, plan.company_id)
                    sentence = _text(submitted) or q.name
                    if corrected:
                        original_text = _text(presenter.lines(answer.value or {}, plan.company_id)) or q.name
                except (UserError, AccessError, KeyError, TypeError, ValueError, AttributeError):
                    sentence = original_text = q.name
            elif isinstance(adapter, TimeAnswer) and adapter.review_access(self.env.company):
                # The plan already permits the reviewer to see the client's
                # answer. Do not load a comparison or any resolved identities.
                try:
                    presenter = adapter_for(plan.env, q)
                    if isinstance(presenter, SchemeHistory):
                        presenter.bind_history(requirement)
                    submitted = presenter.submitted_lines(answer.value or {}, plan.company_id)
                    original_text = _text(submitted) or adapter.previous_text(answer.value or {}) or q.name
                    proposed_lines = presenter.submitted_lines(payload, plan.company_id) if corrected else submitted
                    sentence = _text(proposed_lines) or adapter.previous_text(payload) or q.name
                except (UserError, AccessError, KeyError, TypeError, ValueError, AttributeError):
                    original_text = original_text or adapter.previous_text(answer.value or {}) or q.name
                    sentence = adapter.previous_text(payload) or q.name
            else:
                sentence = adapter.preview(payload) if adapter else q._summary(payload)
            if getattr(adapter, 'name', '') == 'late' and (answer.guided_input or {}).get('auto_bands'):
                added = adapter.added_bands(payload, payload, answer.guided_input['auto_bands'])
                if added:
                    sentence = _text(adapter.lines(payload, plan.company_id, added=added))
            if not corrected and (kept_sentence := answer._kept_sentence()):
                sentence = kept_sentence
            correction_text = sentence if corrected else ''
            words = answer._choice_words()
            if words and payload != answer.value and words not in (sentence or ''):
                sentence = '\n'.join(filter(None, (sentence, words)))
            title = answer._converted_title()
            if title and title not in (sentence or ''):
                sentence = '\n'.join(filter(None, (title, sentence)))
            if answer._answer_notes():
                sentence = '\n'.join(filter(None, [sentence, answer._answer_notes()]))
                if status == 'set' and not requirement.decision:
                    status = 'draft'
            if answer.file_ids:
                sentence = '\n'.join(filter(None, [sentence, ', '.join(answer.file_ids.mapped('name'))]))
            link = adapter.link() if adapter else self._manual_link(q)
            if getattr(adapter, 'check_saved', False) and not adapter.can_open(self.env.company):
                link['action'] = False
            target = link.get('action')
            if target and target not in actions:
                actions[target] = bool(self.env.ref(target, raise_if_not_found=False))
            if not actions.get(target):
                link['action'] = False
            detail = ''
            if status == 'draft' and not (isinstance(adapter, Pack) and adapter.review_access(self.env.company)):
                source = answer.value if isinstance(adapter, Pack) and adapter.name in ('week_people', 'late_groups') else payload
                detail = q._next_detail(source).get('text', '')
            review = {'id': answer.id, 'revision': answer.revision, 'kind': status,
                      'name': q.name if status in ('todo', 'ask') else labels.get(q.bank_key) or q.name,
                      'area': q.area_id.name, 'text': sentence or q.name, 'link': link, 'corrected': corrected,
                      'source': self.env._('Set-up form, %(person)s', person=answer.answered_by.name or plan.company_id.name),
                      'question': q.id, 'detail': detail,
                      'issue': requirement.problem or '', 'save_failed': requirement.save_failed,
                      'todo': requirement.todo or 'new',
                      'suggestion': self._suggestion(q), 'fields': [], 'choices': []}
            if kept_notice or (earlier and earlier.revision < answer.revision and not requirement.decision
                               and not corrected and status == 'draft' and guided):
                review['earlier_correction'] = answer._earlier_answer(earlier.accepted_correction)
            if kept_notice and status == 'manual':
                review.update(read_only=True, kept_notice=True, text=sentence,
                              blocked=self.env._('No change'), link=dict(link, action=False))
            if q.bank_key == 'WS-19':
                # A former failed save cannot offer an edit or retry on a note.
                review.update(issue='', save_failed=False)
            if corrected and not guided and status in ('updated', 'pending'):
                review['value'] = payload
            if isinstance(adapter, Pack) and (corrected or original_text or answer.released_current):
                original = original_text or (answer._answer_text() if answer.value else ', '.join(answer.file_ids.mapped('name')))
                review['client_text'] = '\n'.join(filter(None, (original, answer._answer_notes())))
                review['correction'] = correction_text
            if q.bank_key in ('WS-21', 'TA-10') and not adapter:
                link['label'] = self.env._('Open in settings') if link['action'] else self.env._('Note for your team')
                review.update(read_only=True, settings_note=True)
            if link.get('reason'):
                review.update(detail=link['reason'], blocked=link['reason'], read_only=True, issue='', save_failed=False)
            if isinstance(adapter, SiteBrand) and status == 'manual':
                reason = adapter.save_access(self.env.company, payload)
                if not link['action'] or not adapter.can_open(self.env.company):
                    link['action'] = False
                    reason = self.env._('Ask a Settings administrator to open Branding for you.')
                link['label'] = self.env._('Open in settings')
                review.update(pack=adapter.name, read_only=True, blocked=reason, detail=reason,
                              issue='', save_failed=False, confirmations=[], can_undo=False, already=False)
                lines.append((review, answer, requirement, adapter))
                continue
            if isinstance(adapter, LocalAnswer) and not (answer.released_current or requirement.released_reviewed):
                review['short_summary'] = adapter.short_summary(payload, sentence)
            if isinstance(adapter, PayTable) and isinstance(payload.get('rows'), list):
                count = len(payload['rows'])
                if count > 1:
                    review['short_summary'] = (self.env._('%(count)s months', count=count)
                                               if adapter.name == 'pay_month_dates' else
                                               self.env._('%(count)s pay schemes', count=count))
                if adapter.name == 'pay_month_dates' and include_undo:
                    presenter = adapter_for(plan.env, q)
                    payday = presenter.payday_source(plan.company_id, payload.get('scheme_id'), payload['rows'])
                    if payday:
                        review['payday_note'] = payday['note']
            if submitted:
                review['submitted_lines'] = submitted
            if requirement.problem == 'This change was undone.':
                review['issue'] = review['undone'] = self.env._('This change was undone.')
            if imported and not (document and answer.staff_entered):
                entry = proposed.get(answer.id)
                review['source'] = (plan._document_types().get(entry.source, self.env._('Own words'))
                                    if entry else self.env._('Excel'))
                if guided:
                    review['needs_confirmation'] = True
                elif answer.staff_entered:
                    review['individual_only'] = True
                    review['source'] = self.env._('Entered by staff — the client has not checked this')
                elif not document:
                    # Only the administrator review needs the original file name.
                    # Never put another contact's filename on a delegated form.
                    review['individual_only'] = True
                    if entry and inventory is None:
                        inventory = plan._inventory(plan.main_contact_id, lookup=True)
                    names = [inventory[ref['key']][0].name for ref in entry.evidence or []
                             if ref['key'] in inventory and inventory[ref['key']][1] == 'files'] if entry else []
                    filename = ', '.join(dict.fromkeys(filter(None, names))) if entry else answer.sheet_filename
                    if filename:
                        review['source'] = self.env._("From the client's file %(name)s — the client has not checked this",
                                                       name=filename)
                    elif sheet or entry.source == 'files':
                        review['source'] = self.env._("From the client's file — the client has not checked this")
                    else:
                        review['source'] = self.env._("From a suggestion — the client has not checked this")
            if status == 'pending':
                review['request'] = requirement.request_ref
            if adapter and not isinstance(adapter, Pack) and (status == 'draft' or requirement.problem):
                review['fields'] = self._edit_fields(q)
                review['choices'] = q._choices() if q.shape == 'choice' else []
                review['single'] = q.bank_key in ('CO-01', 'CO-02', 'CO-03', 'CO-05', 'LE-12', 'LE-13')
                review['needs_date'] = adapter.needs_date
                review['value'] = payload
                review['amount_help'] = bool(q.process_key)
            lines.append((review, answer, requirement, adapter))
        return lines, skipped

    @api.model
    def _suggestion(self, question):
        if question.bank_key == 'EX-04':
            return self.env._('Payobook always asks for a receipt. Check any extra steps with Finance.')
        if question.bank_key == 'PE-01':
            return self.env._('Ask the people team to check and add missing departments before importing staff.')
        if question.bank_key == 'CO-06':
            return self.env._('Choose a language for each person and check translated documents separately.')
        if question.bank_key == 'PY-27':
            return question.detail
        if question.bank_key == 'WF-28':
            return self.env._('Ask the roster planner to check rest days before publishing each week.')
        return self.env._('Ask the team to check this by hand until it can be set up.')

    @api.model
    def _review_kind(self, answer, requirement, adapter, payload):
        q = answer.question_id
        if answer.state == 'talk':
            return 'ask'
        if requirement.decision in ('updated', 'rejected', 'pending'):
            return requirement.decision
        if isinstance(adapter, SiteBrand):
            return 'manual'
        if q.bank_key in ('CO-06', 'WF-28', 'PE-01', 'EX-04', 'PY-27'):
            return 'todo'
        if not adapter:
            return 'manual'
        if isinstance(adapter, Pack):
            return 'draft'
        if requirement.decision == 'accepted':
            return 'set'
        if requirement.accepted_correction or adapter.review or payload.get('choice') == 'other' or adapter.validate(payload):
            return 'draft'
        return 'set'

    @api.model
    def _review_token(self, plan, lines):
        data = [(r['id'], r['revision'], r['kind'], r['todo'], req.id, r.get('before'),
                 r.get('blocked'), r.get('already'), r.get('individual_only'), r.get('value') if r.get('pack') else None,
                 r.get('confirmations'), r.get('save_failed'), r.get('issue'),
                 r.get('current_lines'), r.get('can_undo'), r.get('revision_key'), r.get('month_notice'))
                for r, _, req, _ in lines if r['kind'] != 'unavailable']
        # JSONB can return object keys in a different order on the next RPC.
        # Hash the values, not their transient in-memory order.
        data.sort(key=lambda row: row[0])
        encoded = json.dumps([self.env.company.id, plan.id, data], sort_keys=True).encode()
        if plan and plan.apply_user_id.id == self.env.uid and plan._client_apply_on():
            return tools.hmac(plan.env, 'client-setup-return', plan.apply_guard['grant'] + encoded.decode())
        return hashlib.sha256(encoded).hexdigest()

    @api.model
    def _review_later(self, plan, stored=None):
        if not plan:
            return []
        # The administrator still needs the unavailable-setting notice,
        # even when the client has no question to answer or the site is live.
        questions = plan._plan_questions()
        unavailable = plan._unavailable_questions(questions)
        later = plan._later_questions(questions - unavailable)
        # Reuse the read-only notices. History never enters the actionable
        # rows, their counters, the review token or a batch selection.
        items = []
        sources = plan._document_types()
        for line in plan.env['pb.cs.line'].search([
                ('plan_id', '=', plan.id), '|', ('released_history', '=', True),
                '&', ('target_id.retired_into', '!=', False), ('dropped', '=', False)]):
            q = line.target_id
            if (line.private_contact_id or q.hidden_from_client) and not self.env.user.has_group('base.group_system'):
                continue
            source = sources.get(line.source, self.env._('Files'))
            proof = [ref.get('quote') for ref in line.evidence or []]
            notes = [source, line.statement, line.quote, *proof, q._legacy_summary(line.proposal or {})]
            items.append(dict(id=q.id, history_key='line-%s' % line.id, name=q._released_title(), link=False,
                              reason=' · '.join(dict.fromkeys(filter(None, notes)))))
        _saved, past_answers = self._unavailable_approval_answers(plan)
        for answer in past_answers:
            q = answer.question_id
            if not (answer.value or answer.clarification or answer.file_ids):
                continue
            reason = self.env._('This kind of request is not switched on here.')
            details = [answer._explanation(), *answer.file_ids.mapped('name')]
            items.append(dict(id=q.id, history_key='answer-%s' % answer.id, name=q.name, link=False,
                              reason=' · '.join(filter(None, [reason, *details]))))
        for answer in plan.env['pb.cs.answer'].search([
                ('plan_id', '=', plan.id), '|', ('question_id.retired_into', '!=', False),
                ('question_id.hidden_from_client', '=', True)]):
            question = answer.question_id
            if question.hidden_from_client and not self.env.user.has_group('base.group_system'):
                continue
            title = question._released_title() if answer.released_value else question.name
            explanation = answer._explanation()
            if answer.released_value and title != question.name:
                explanation = explanation.removeprefix(title + '\n')
            history = [explanation]
            files = []
            if self.env.user.has_group('base.group_system'):
                files = [dict(id=f.id, name=f.name) for f in answer.file_ids]
            else:
                history.extend(answer.file_ids.mapped('name'))
            if answer.value or files or any(history):
                reason = (self.env._('Now asked under %(question)s', question=question.retired_into.name)
                          if question.retired_into else self.env._('Earlier answer'))
                if question.bank_key == 'WF-25':
                    reason += ' · ' + self.env._('See the question “Who should sign off on unlocking a day of attendance?”')
                link = False
                if question.bank_key == 'EX-08':
                    reason += ' · ' + self.env._('See the approval questions for business trips, expense claims and trip cash advance settlements.')
                if question.bank_key == 'OP-04':
                    reason += ' · ' + plan.env.ref('pb_client_setup.q_hi_15').name
                if (question.bank_key in ('EX-08', 'NS-09', 'NS-10') and not answer.released_value
                        or question.area_id in self._stage_eight_areas()) and self.env.user.has_group('base.group_system'):
                    destination = self._manual_link(question)
                    if destination['action']:
                        link = destination
                    elif question.bank_key in ('WS-01', 'WS-02', 'WS-03', 'WS-04', 'WS-05', 'WS-06', 'WS-24'):
                        reason += ' · ' + destination['label']
                roles = False
                if question.bank_key == 'NS-13':
                    roles = self._manual_link(plan.env.ref('pb_client_setup.q_ws_19'))
                items.append(dict(id=question.id, history_key='answer-%s' % answer.id,
                                  name=title, link=link, roles=roles, files=files,
                                  reason=' · '.join(filter(None, [reason, *history]))))
        answers = plan.env['pb.cs.answer'].search([
            ('plan_id', '=', plan.id), ('state', '=', 'answered'),
            ('question_id', 'in', questions.filtered(
                lambda q: q.process_key or q.adapter_key in ('approval_holders', 'trip_cost_types')).ids)])
        decisions = answers._requirements_by_answer()
        for answer in answers:
            pack = answer.question_id._pack()
            if pack and not answer.usual_route and pack.no_change(answer._guided_value(decisions[answer.id])):
                items.append(dict(id=answer.question_id.id, history_key='kept-%s' % answer.id,
                                  name=answer.question_id.name, link=False, kept_route=pack.name == 'approval_route', reason=self.env._('No change')))
        for question in unavailable:
            notice = question._pack().later(plan.company_id)
            row = (stored or {}).get(question.id, {})
            items.append(dict(id=question.id, name=question.name, status=notice['status'], reason=notice['admin'],
                              link=False, read_only=True, text=row.get('text'), words=row.get('words')))
        for question in questions.browse(list(later)):
            pack = adapter_for(self.env, question)
            link = pack.review_link(plan.company_id, None)
            action = self.env.ref(link['action'], raise_if_not_found=False) if link.get('action') else False
            if action and pack.can_open(plan.company_id):
                link['label'] = action.sudo().name
            else:
                link = False
            items.append(dict(id=question.id, name=question.name, reason=later[question.id]['admin'],
                              status=later[question.id].get('status'), link=link))
        return items

    @api.model
    def review_settings(self, check_id=False, person_search=''):
        plan = self._review_plan(checking=True)
        if not self.env.su and plan and plan.apply_user_id.id == self.env.uid and plan._client_apply_on():
            service = self.with_context({'allowed_company_ids': self.env.company.ids, 'lang': self.env.lang,
                                         'tz': self.env.user.tz or 'UTC'})

            def review():
                lines, _ = service._review_lines(plan, record_matches=False)
                return plan._manager_review(service, lines, check_id)

            return plan._run_application(review)
        if plan and plan.apply_user_id and plan._client_apply_on():
            error = plan._run_application()
            if error:
                return error
        lines, skipped = self._review_lines(plan)
        if check_id:
            for row, answer, requirement, pack in lines:
                if row['id'] == check_id and isinstance(pack, Pack) and row.get('value'):
                    if row.get('people_to_choose') and isinstance(person_search, str):
                        if pack.name in ('week_people', 'late_groups'):
                            names = [person['name'] for person in row['people_to_choose']]
                            row['person_choices'] = pack.person_choices(person_search[:150], names=names)
                        else:
                            row['person_choices'] = pack.person_choices(person_search[:150])
                    row['warnings'] = pack.warnings(row['value'], self.env.company)
                    if not row['blocked'] and row['kind'] in ('draft', 'updated'):
                        row['example_fields'] = pack.example_fields(row['value'], self.env.company)
                    break
        shown = {row['question'] for row, *_ in lines if row.get('kept_notice')}
        stored = {row['question']: row for row, *_ in lines if row['kind'] == 'unavailable'}
        return {'journey': self._journey('configure'), 'company': self.env.company.name, 'live': self._is_live(),
                'admin': self.env.user.has_group('base.group_system'), 'skipped': skipped,
                'has_manager': bool(plan and plan.apply_user_id and plan._client_apply_on()),
                'payai': plan._payai_panel(),
                'uploads': plan._start_review(self._can_manage_plan()) if plan else [],
                'later': [item for item in self._review_later(plan, stored) if item['id'] not in shown
                          or not item.get('history_key', '').startswith('kept-')],
                'rows': [row for row, *_ in lines if row['kind'] != 'unavailable'],
                'token': self._review_token(plan, lines)}

    @api.model
    def _review_after_change(self, check_id=False, previous_matches=None):
        self.env.invalidate_all()
        result = self.review_settings(check_id=check_id)
        if previous_matches:
            # Suggestions for this response only. The draft still needs an
            # explicit match and the normal active employee and company checks.
            pack, previous = previous_matches
            for draft in result['rows']:
                if draft['id'] != check_id or not draft.get('people_to_choose'):
                    continue
                people = draft['people_to_choose']
                names = [person['name'] for person in people]
                if [name for name, ident in previous] != names:
                    break
                choices = pack.person_choices('', names=names, include=[ident for name, ident in previous])
                draft['person_choices'] = choices
                active = {choice['id'] for choice in choices}
                for person, (name, ident) in zip(people, previous):
                    if ident in active:
                        person['selected'] = ident
                break
        return result

    @api.model
    def review_example(self, token, answer_id, inputs):
        self = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang,
                                  'tz': self.env.user.tz or 'UTC'})
        plan = self._review_plan()
        lines, _skipped = self._review_lines(plan, record_matches=False)
        if token != self._review_token(plan, lines):
            raise UserError(self.env._('These answers have changed. Open the review again.'))
        for row, answer, requirement, pack in lines:
            if (row['id'] == answer_id and isinstance(pack, Pack) and row.get('value')
                    and not row['blocked'] and row['kind'] in ('draft', 'updated')):
                if not isinstance(inputs, dict):
                    break
                # This review grants read access to the selected company's examples.
                # The owning services validate the inputs and do not save anything.
                # Approval Matrix and time settings use the signed-in reviewer's rights.
                if pack.name != 'approval_route' and not isinstance(pack, TimeChecks):
                    pack = adapter_for(self.sudo().env, answer.question_id)
                controls = pack.example_fields(row['value'], self.env.company)
                if 'search' in inputs:
                    term = inputs['search']
                    if (not isinstance(term, str) or len(term) > 150
                            or not any(field['type'] == 'person' for field in controls)):
                        break
                    return {'employees': pack.example_people(term)}
                values = {field['key']: inputs[field['key']] for field in controls if field['key'] in inputs}
                return {'text': pack.example(row['value'], self.env.company, values)}
        raise UserError(self.env._('Choose a current row and try again.'))

    @api.model
    def change_review(self, token, action, answer_id=False, value=None):
        # Only the real caller and the selected company reach a target. RPC context
        # must never provide approval-engine flags, defaults or a different company.
        self = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang,
                                  'tz': self.env.user.tz or 'UTC'})
        returning = action == 'send_back'
        plan = self._review_plan(changing=True, returning=returning, checking=returning)
        if returning and not self.env.su and plan.apply_user_id.id == self.env.uid and plan._client_apply_on():
            return plan._run_application(lambda: self._change_review(plan, token, action, answer_id, value))
        return self._change_review(plan, token, action, answer_id, value)

    def _change_review(self, plan, token, action, answer_id, value):
        lines, skipped = self._review_lines(plan)
        if token != self._review_token(plan, lines):
            if action == 'send_back' and plan._client_apply_on():
                return dict(error=self.env._('This changed while you were reading. Read it again.'))
            raise UserError(self.env._('These answers have changed. Open the review again.'))
        if action == 'update':
            ready = {row['id'] for row, *_ in lines if (row['kind'] == 'set' and not row.get('individual_only')) or (
                row.get('pack') and row['kind'] == 'draft' and value is not None
                and not row.get('waiting_confirmation'))}
            if value is not None:
                if (not isinstance(value, list) or not value or any(type(i) is not int for i in value)
                        or not set(value) <= ready):
                    raise UserError(self.env._('Select settings that are ready to update.'))
                ready = set(value)
            # Breaks and rates amend the shift policy. The late bands are
            # required when confirming the very first policy.
            priority = {'WF-07': 1, 'WF-06': 2, 'WF-08': 3, 'WF-09': 3, 'WF-10': 3, 'WF-11': 3, 'WF-13': 4}
            skipped_reasons = {}
            for row, answer, requirement, adapter in sorted(
                    lines, key=lambda line: priority.get(line[1].question_id.bank_key, 0)):
                if row['id'] not in ready:
                    continue
                if self._confirmation_block(answer, adapter):
                    skipped_reasons[row['id']] = (self.env._('Ask the client to confirm this answer first.')
                                                  if isinstance(adapter, Pack)
                                                  else self.env._('Check and accept this answer on its own first.'))
                    continue
                if (isinstance(adapter, RuleSetPack) and not adapter.starts_rules or
                        isinstance(adapter, Pack) and adapter.name == 'overtime_rules'):
                    # A preceding late-arrival save may have activated the rules.
                    # Recheck access, blockers and ticks against that policy.
                    row = dict(row, confirmations=[])
                    self._pack_review(row, answer, requirement, adapter)
                reason = row.get('blocked') or '\n'.join(w['message'] for w in row.get('confirmations', []))
                if not reason and isinstance(adapter, ShiftPolicy):
                    reason = adapter.first_rule_issue()
                if reason:
                    skipped_reasons[row['id']] = reason
                else:
                    self._apply_review_answer(answer, requirement, adapter)
            result = self._review_after_change()
            skipped_rows = []
            saved = 0
            for row in result['rows']:
                if row['id'] not in ready:
                    continue
                if row['kind'] == 'updated':
                    saved += 1
                else:
                    if row['id'] in skipped_reasons:
                        # The response may now have a different blocker, or none.
                        # This annotation belongs to the batch, not the token or a saved decision.
                        current = row.get('blocked') or '\n'.join(w['message'] for w in row.get('confirmations', []))
                        if current:
                            row['batch_reason'] = current
                        reason = current or skipped_reasons[row['id']]
                    else:
                        reason = row.get('issue') or row.get('blocked') or self.env._('Waiting for approval')
                    skipped_rows.append({'name': row['name'], 'reason': reason})
            result['batch_skipped'] = skipped_rows
            result['batch_summary'] = {'saved': saved, 'not_saved': len(ready) - saved}
            return result
        for row, answer, requirement, adapter in lines:
            if row['id'] != answer_id:
                continue
            returning = action == 'send_back' and row.get('can_send_back')
            if action == 'send_back' and plan.apply_user_id.id == self.env.uid and plan._client_apply_on():
                returning = (plan._signed_in_manager() and type(answer_id) is int and row['kind'] == 'draft'
                             and not row.get('waiting_confirmation') and plan._allows_application(answer.question_id, adapter))
            if not returning and not self.env.user.has_group('base.group_system'):
                raise AccessError(self.env._('Only a platform administrator can update settings.'))
            if action in ('send_back', 'accept'):
                check_credentials(self.env, value)
            if row.get('read_only') and not returning:
                raise UserError(row['blocked'])
            if adapter is None and action in ('accept', 'reject'):
                raise UserError(self.env._('Check this note in settings.'))
            matches = None
            if (action in ('rematch_people', 'undo') and row.get('pack') in ('week_people', 'late_groups')
                    and requirement.reviewed and requirement.revision == answer.revision):
                matches = (adapter, [(name, ident) for item in requirement.reviewed.get('rows', [])
                                     for name, ident in zip(item.get('people', []), item.get('employee_ids', []))])
            if action == 'rematch_people' and row['kind'] == 'draft' and row.get('can_rematch'):
                self._save_review(answer, requirement, {'reviewed': False, 'problem': False})
                return self._review_after_change(check_id=answer_id, previous_matches=matches)
            if (action == 'resolve_people' and isinstance(adapter, Pack) and adapter.resolve_people
                    and row['kind'] == 'draft' and row.get('people_to_choose') and not row.get('needs_confirmation')):
                # Resolve only the names the client supplied. This is still a
                # draft. A fresh review and its ticks are required to publish.
                resolved = adapter.resolve_people(row['value'], value)
                self._save_review(answer, requirement, {'reviewed': resolved, 'problem': False})
                return self._review_after_change(check_id=answer_id)
            if isinstance(adapter, Pack) and action == 'send_back' and row['kind'] == 'draft':
                recipient = answer.delegated_to
                if not recipient and plan.mode != 'analyst':
                    recipient = plan.contact_ids.filtered(lambda contact: contact.user_id == answer.answered_by)[:1]
                if not recipient or answer.question_id not in plan._question_scope(recipient):
                    recipient = plan.main_contact_id
                plan._check_document_recipient(recipient, answer.question_id.id)
                reason = value.get('reason') if isinstance(value, dict) else ''
                reason = reason.replace('\x00', '').strip()[:500] if isinstance(reason, str) else ''
                changes = {'state': 'talk', 'revision': answer.revision + 1,
                           'guided_input': dict(answer.guided_input or {}, return_reason=reason)}
                if plan.mode == 'analyst' and not answer.delegated_to:
                    changes['delegated_to'] = plan.main_contact_id.id
                answer._write_revision(changes)
                document = self._document(plan, plan.env['pb.cs.contact'])
                number = plan._document_numbers()[answer.id]
                self._change_document('send', document['token'], number=number, review_recipient=recipient)
                return self._review_after_change()
            if action == 'apply' and row.get('individual_only') and row['kind'] == 'set':
                self._apply_review_answer(answer, requirement, adapter, individual=True)
                return self._review_after_change()
            if isinstance(adapter, Pack) and action in ('apply', 'undo'):
                # Each adapter belongs to this review row and request only.
                # A batch selection cannot acknowledge a publication warning.
                warnings = row.get('confirmations') or []
                offered = [warning['code'] for warning in warnings]
                accepted = value.get('confirm') if isinstance(value, dict) else None
                if isinstance(accepted, str):
                    accepted = [accepted]
                if (isinstance(accepted, list) and all(isinstance(code, str) for code in accepted)
                        and sorted(accepted) == sorted(offered)):
                    adapter.confirmations = tuple(accepted)
                if action == 'undo':
                    self._undo_pack(answer, requirement, adapter)
                elif row['kind'] == 'draft' and not row.get('blocked'):
                    self._apply_review_answer(answer, requirement, adapter)
                elif row.get('blocked'):
                    raise UserError(row['blocked'])
                else:
                    break
                return self._review_after_change(check_id=answer_id, previous_matches=matches)
            if row['kind'] == 'todo' and action == 'todo' and value in ('new', 'planned', 'done'):
                changes = {'todo': value}
            elif (row['kind'] == 'draft' or row['issue']) and action == 'reject':
                changes = {'decision': 'rejected', 'problem': False, 'accepted_correction': False, 'correction_base': False}
            elif (row['kind'] == 'draft' or row['issue']) and action == 'accept':
                if isinstance(adapter, Pack) and (value is not None or row.get('blocked')):
                    raise UserError(row.get('blocked') or self.env._('Ask the client to confirm this change first.'))
                correction = answer._plain_correction(requirement)
                payload = (answer.question_id._clean_answer(value) if value is not None
                           else correction or answer.value or {})
                if adapter.needs_date and value is not None:
                    payload['start'] = value.get('start')
                if payload.get('choice') == 'other':
                    raise UserError(self.env._('Choose an available setting before accepting the draft.'))
                issues = adapter.validate(payload)
                if issues:
                    raise UserError(issues[0])
                changes = {'decision': 'accepted', 'reviewed': payload, 'problem': False}
                if not correction and requirement.accepted_correction:
                    changes.update(accepted_correction=False, correction_base=False)
                if value is not None:
                    changes['accepted_correction'] = payload if answer_changed(answer.value, payload) else False
                    changes['correction_base'] = dict(value=answer.value) if changes['accepted_correction'] else False
            else:
                break
            self._save_review(answer, requirement, changes)
            return self._review_after_change()
        raise UserError(self.env._('Choose a current row and try again.'))

    @api.model
    def _save_review(self, answer, requirement, changes):
        if 'problem' in changes and not changes['problem']:
            changes = dict(changes, save_failed=False)
        if 'reviewed' in changes:
            changes = dict(changes, released_reviewed=False)
        if not requirement:
            return answer.env['pb.cs.requirement'].create(dict(changes, answer_id=answer.id, revision=answer.revision))
        requirement.write(changes)
        return requirement

    @contextmanager
    def _setting_savepoint(self, adapter):
        try:
            with self.env.cr.savepoint():
                yield
        except Exception:
            # A read-back can cache a parameter from inside the rolled-back
            # savepoint. The record cache reset does not clear this registry cache.
            if getattr(adapter, 'own_rights', False) or getattr(adapter, 'name', None) in ('self_service_time', 'pay_change_alert'):
                self.env.registry.clear_cache('stable')
            elif getattr(adapter, 'name', None) == 'people_scope':
                self.env.registry.clear_cache()
            raise

    @api.model
    def _confirmation_block(self, answer, adapter):
        # Read the source records under the plan lock, independently of UI rows.
        if isinstance(adapter, Pack):
            return answer.state != 'answered' or answer._awaiting_confirmation()
        return answer._awaiting_confirmation()

    @api.model
    def _check_apply_confirmation(self, answer, requirement, adapter, individual):
        if self._confirmation_block(answer, adapter):
            if isinstance(adapter, Pack) or answer._start_unchecked():
                raise UserError(self.env._('Ask the client to confirm this answer first.'))
            if not (individual and answer.state == 'answered' and requirement.answer_id == answer
                    and requirement.revision == answer.revision and requirement.decision == 'accepted'):
                raise UserError(self.env._('Check and accept this answer on its own first.'))

    @api.model
    def _apply_answer(self, answer, requirement, adapter, *, individual=False, pressed_by=None):
        self._check_apply_confirmation(answer, requirement, adapter, individual)
        if isinstance(adapter, Pack):
            return self._apply_pack(answer, requirement, adapter, pressed_by=pressed_by)
        payload = answer._plain_correction(requirement) or answer.value or {}
        problems = adapter.validate(payload)
        if problems:
            raise UserError(problems[0])
        fingerprint = self._fingerprint(answer, payload)
        result = adapter.apply(payload)
        if result['state'] == 'pending':
            self._save_review(answer, requirement, {
                'decision': 'pending', 'request_ref': result['request_id'], 'fingerprint': fingerprint,
                'records': result['records'], 'problem': False})
            return
        saved = self._save_review(answer, requirement, {
            'decision': 'updated', 'records': result['records'], 'fingerprint': fingerprint, 'problem': False})
        self._review_source(saved, adapter, payload)

    @api.model
    def _apply_review_answer(self, answer, requirement, adapter, *, individual=False):
        # Only the review retains a failed attempt. The client door owns its
        # transaction and must not write a decision or history on refusal.
        self._check_apply_confirmation(answer, requirement, adapter, individual)
        try:
            with self._setting_savepoint(adapter):
                return self._apply_answer(answer, requirement, adapter, individual=individual)
        except OperationalError:
            raise
        except AccessError:
            problem = self.env._('Ask someone who can change this setting to check it.')
        except UserError as error:
            problem = str(error)
            if 'odoo' in problem.lower() or '_' in problem or 'Traceback' in problem:
                problem = self.env._('Open this setting and check the details before trying again.')
        except (ValueError, TypeError, KeyError):
            problem = self.env._('Check the names, numbers and dates. Use year-month-day for dates.')
        except Exception:
            _logger.exception('Could not apply reviewed answer %s', answer.id)
            problem = self.env._('Open this setting and check the details before trying again.')
        self._save_review(answer, requirement, {'problem': problem, 'save_failed': True})

    @api.model
    def _record_match(self, answer, requirement, pack, payload):
        # Check uses the same target IDs as a real save. No settings write,
        # fabricated source or undo snapshot for an existing rule.
        if pack.name == 'trip_cost_types':
            pack.service(self.env.company)._setup_lock()
        snapshot = {'already': True}
        if isinstance(pack, SchemeHistory):
            snapshot['schemes'] = pack.scheme_snapshot(self.env.company, payload)
        return self._save_review(answer, requirement, {
            'decision': 'updated', 'before': snapshot, 'reviewed': payload,
            'records': pack.target_ids(self.env.company, payload),
            'fingerprint': self._fingerprint(answer, payload), 'problem': False})

    @api.model
    def _apply_pack(self, answer, requirement, pack, *, pressed_by=None):
        if self._confirmation_block(answer, pack):
            raise UserError(self.env._('Ask the client to confirm this answer first.'))
        company = self.env.company
        reviewed = requirement.reviewed if pack.resolve_people else None
        source = self._pack_input(answer, requirement, pack)
        payload = pack.review_payload(company, source, reviewed)
        reason = pack.blocked(company, payload)
        if reason:
            raise UserError(reason)
        before = pack.current(company, payload)
        if pack.equal(before, payload):
            return self._record_match(answer, requirement, pack, payload)
        reason = pack.save_access(company, payload)
        if reason:
            raise UserError(reason)
        snapshot = {'value': before, 'hidden': pack.hidden(company, payload)}
        if before is None:
            snapshot['lines'] = pack.unreadable(company, payload)
            snapshot['before_not_set'] = pack.not_set_yet(company)
        # Apply the original keep/remove instructions. Verify the complete
        # expected profile, including every value that was meant to stay put.
        instructions = source if isinstance(pack, OptionalValues) or pack.name == 'hiring_people' else payload
        records = pack.apply(instructions, company, snapshot=snapshot)
        actual = pack.verify(company, payload, payload)
        snapshot['saved_hidden'] = pack.saved_hidden(company, payload, snapshot)
        if isinstance(pack, SchemeHistory):
            snapshot['schemes'] = pack.scheme_snapshot(company, actual)
        saved = self._save_review(answer, requirement, {
            'decision': 'updated', 'before': snapshot, 'reviewed': actual,
            'records': records, 'fingerprint': self._fingerprint(answer, actual), 'problem': False})
        saved.write(dict(applied_by=pressed_by or self.env.uid, applied_at=fields.Datetime.now(),
                         permission_user_id=self.env.uid if pressed_by else False,
                         applied_by_client=bool(pressed_by), taken_back=False))
        self._review_source(saved, pack, actual)
        return saved

    @api.model
    def _undo_pack(self, answer, requirement, pack):
        company = self.env.company
        saved = requirement.reviewed
        snapshot = pack.review_snapshot(requirement)
        if isinstance(pack, SchemeHistory):
            pack.bind_history(requirement)
        records = requirement.records
        protected = {}
        if (isinstance(pack, PayMonthDates) and saved and snapshot.get('value')
                and not pack.undo_blocked(company, saved)):
            pack._calendar(company).browse(records or [])._lock_months()
            saved, records, snapshot, protected = pack.undo_scope(company, saved, records, snapshot)
            if not records and protected:
                raise UserError(pack.month_messages(protected, saved=True))
        before = snapshot.get('value')
        issue = pack.undo_issue(company, snapshot)
        if issue:
            raise UserError(issue)
        kept = (answer.state == 'answered' and pack.no_change(answer.value or {})
                and requirement.answer_id == answer and requirement.revision < answer.revision)
        if (requirement.decision != 'updated' or not saved or not pack.can_restore(snapshot)
                or (requirement.revision != answer.revision and not kept) or pack.undo_blocked(company, saved)
                or not pack.same_target(company, saved, records)
                or not pack.equal(pack.current(company, saved), saved)
                or not pack.matches_saved_hidden(company, saved, snapshot)):
            raise UserError(self.env._('This setting has been changed since. Open it in settings to change it.'))
        reason = pack.save_access(company, before, undo=True)
        if reason:
            raise UserError(reason)
        with self._setting_savepoint(pack):
            restore = pack.restore_rules if isinstance(pack, RuleSetPack) else pack.restore_snapshot
            restored = restore(company, saved, records, snapshot)
            message = (pack.month_messages(protected, undone=True) if protected
                       else self.env._('This change was undone.'))
            self.env['pb.settings.source'].sudo().create({
                'company_id': company.id, 'step_ref': pack.ref, 'origin': 'manual',
                'restored_overtime_id': restored if pack.name == 'overtime_rules' else False,
                'sentence': pack.history(snapshot, company, undo=True) if pack.name == 'people_scope' else message,
                'author_id': self.env.uid,
                'answered_on': fields.Date.today(), 'requirement_id': requirement.id,
                'reader_group_id': self.env.ref('base.group_system').id})
            history = {'kept_months': protected} if protected else False
            if pack.name in ('job_levels', 'cost_centres'):
                levels = getattr(pack, '_just_archived_levels', [])
                if restored or levels:
                    history = {'archived': restored, 'archived_levels': levels}
            correction = requirement.accepted_correction if not kept else False
            requirement.write(dict(decision='accepted' if correction else False, fingerprint=False,
                                   reviewed=correction, accepted_correction=correction, records=False,
                                   before=history, save_failed=False,
                                   taken_back=message if protected else 'This change was undone.',
                                   applied_by=False, applied_at=False, applied_by_client=False, permission_user_id=False,
                                   problem=False if protected else 'This change was undone.'))

    @api.model
    def _application_history(self, saved):
        enabled = self._client_apply_on()
        when = self._review_datetime(saved.applied_at) if enabled else format_date(self.env, saved.applied_at)
        if not saved.permission_user_id:
            return self.env._('Applied by the client: %(name)s, %(date)s',
                              name=saved.applied_by.name, date=when)
        return self.env._('Applied by the client: %(name)s, %(date)s. Permission given by %(admin)s.',
                          name=saved.applied_by.name, date=when,
                          admin=(saved.permission_user_id.name if self.env.user.has_group('base.group_system')
                                 else self.env._('Payobook team')))

    @api.model
    def _review_source(self, saved, adapter, payload):
        answer = saved.answer_id
        scope = isinstance(adapter, Pack) and adapter.name == 'people_scope'
        # Only the access team's existing approval can complete an old request.
        old_role = adapter is None and answer.question_id.bank_key == 'WS-19'
        sentence = (answer.question_id._legacy_summary(payload) if old_role else
                    adapter.history(saved.before, answer.plan_id.company_id) if scope else
                    _text(adapter.lines(payload, answer.plan_id.company_id)) if isinstance(adapter, OptionalValues)
                    else adapter.preview(payload))
        self.env['pb.settings.source'].sudo().create({
            'company_id': answer.plan_id.company_id.id, 'step_ref': 'access' if old_role else adapter.ref, 'origin': 'form',
            'sentence': ((self._application_history(saved) + ' ') if saved.applied_by_client else '')
                        + (sentence or answer.question_id.name),
            'permission_user_id': saved.permission_user_id.id,
            'author_id': saved.applied_by.id if saved.applied_by_client else (
                self.env.uid if scope else answer.answered_by.id or self.env.uid),
            'answered_on': fields.Date.today() if scope or saved.applied_by_client else fields.Date.to_date(answer.write_date),
            'requirement_id': saved.id,
            'reader_group_id': self.env.ref('base.group_system').id})


class SetupAccessRequest(models.Model):
    _inherit = 'pb.access.request'

    def _setup_requirement(self, request):
        if not request.id or self.approval_request_id != request:
            return self.env['pb.cs.requirement']
        return self.env['pb.cs.requirement'].sudo().search([
            ('request_ref', '=', request.id), ('decision', '=', 'pending'), ('answer_id.question_id.bank_key', '=', 'WS-19'),
            ('answer_id.plan_id.company_id', '=', self.company_id.id)], limit=1)

    def _still_pending(self, requirement):
        # Reuse the review's decision selection, including corrections, later
        # attachments and any newer decision that superseded this request.
        answer = requirement.answer_id
        plan = answer.plan_id
        lines, _skipped = plan._form_lines(plan, answer.question_id, document=True)
        return any(current == requirement and row['kind'] == 'pending'
                   for row, _answer, current, _adapter in lines)

    def _approval_apply(self, request):
        requirement = self._setup_requirement(request)
        if requirement:
            answer = requirement.answer_id
            plan = answer.plan_id
            plan._lock_for_change()
            valid = (not plan._is_live() and answer.active and answer.state == 'answered'
                     and answer.question_id in plan._question_scope(plan.main_contact_id))
            if valid and answer.revision != requirement.revision:
                valid = self._still_pending(requirement)
            if not valid:
                raise UserError(self.env._('Set-up has changed or ended. Check the role in Settings.'))
        result = super()._approval_apply(request)
        if requirement and self.state == 'applied':
            requirement.write({'decision': 'updated'})
            plan._review_source(requirement, None,
                                answer._plain_correction(requirement) or answer.value)
        return result

    def _lock_refusal_plan(self, plan):
        # Do not wait for a client save. Once locked, use the usual plan
        # update so an editor with an older snapshot has to retry.
        self.env.cr.execute('SELECT id FROM pb_cs_plan WHERE id = %s FOR UPDATE NOWAIT', [plan.id])
        plan._lock_for_change()

    def _approval_reject(self, request, reason):
        requirement = self._setup_requirement(request)
        result = super()._approval_reject(request, reason)
        if requirement:
            revision = requirement.answer_id.revision
            deferred = 0
            try:
                with self.env.cr.savepoint():
                    self._lock_refusal_plan(requirement.answer_id.plan_id)
                    requirement._apply_refusal_to_revisions()
            except Exception:
                deferred = revision
                _logger.warning('Deferred set-up refusal for request %s until the next review.', request.id,
                                exc_info=True)
            requirement.write(dict(decision='rejected', fingerprint=False, accepted_correction=False,
                                   correction_base=False, refusal_revision=deferred))
        return result


class Launch(models.AbstractModel):
    _inherit = 'pb.settings'

    @api.model
    def go_live(self, page='main', visible=None):
        if page == 'main':
            self._require_system()
            # Launch applies to the database. Serialize with every company's
            # set-up transaction, so an older snapshot cannot apply afterwards.
            for plan in self.env['pb.cs.plan'].sudo().search([], order='id'):
                plan._lock_for_change()
                if plan.main_contact_id.user_id and not plan._is_live() and not plan.with_company(plan.company_id)._all_signed():
                    raise UserError(self.env._('Ask the main contact to sign each area before going live.'))
        return super().go_live(page, visible)
