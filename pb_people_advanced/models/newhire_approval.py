# -*- coding: utf-8 -*-
"""Adding somebody to the payroll is a maker-checker moment.

WHAT WAS TRUE BEFORE. Two guided wizards — "add an employee" and "give them a
contract" — created an employee record and a contract with a wage on it, with
NO permission check of any kind in this module. Anybody who could reach the
screen could put a person on the payroll at any salary.

WHAT IS TRUE NOW. Two things, and the first matters more:

  1. **A permission.** Both doors need the HR role. They always should have.
  2. **A proposal.** The person and the contract are written down and created
     when the route says yes — the HR lead by default, which is exactly the
     maker-checker pair a payroll audit asks for.

ONE PROPOSAL FOR BOTH. "Add an employee and give them a contract" is one press
on the screen and it is one proposal here, carried out in the same order: the
employee first, the contract second, against the employee that was just made.
Two proposals would have meant an employee with no contract sitting on the
payroll while the second one waited.
"""

import logging

from odoo import _, api, models
from odoo.tools.translate import LazyTranslate
from odoo.exceptions import AccessError, UserError

from odoo.addons.biz_approval_workflow.models.chain_shim import (
    role_step, route,
)

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

#: Kind labels a person reads in their own language (the request's headline
#: when it has no title, and the Approval Matrix's kind list). The shared
#: approval layer returns `_proposal_kind_labels` as plain text; these are
#: translated when they are shown (SETTINGSFLOW tidy 2026-12-09, the
#: pb_pay `band_active` pattern).
KIND_WORDS = {
    'employee': _lt('Add somebody to the payroll'),
    'contract': _lt('Give somebody a contract'),
}

NEWHIRE_PROCESS_KEY = 'newhire'

#: What putting somebody on the payroll has always needed, and never checked.
NEWHIRE_GROUPS = ('hr.group_hr_user', 'hr.group_hr_manager')

#: "This write IS the approved change."
NEWHIRE_WRITE = 'pb_newhire_approved_write'


def require_hr(env):
    """The permission these two wizards shipped without."""
    user = env.user
    if user._is_superuser() or any(user.has_group(x) for x in NEWHIRE_GROUPS):
        return True
    raise AccessError(_(
        "Adding somebody to the payroll, or giving them a contract, is for "
        "HR. Ask somebody in HR to do this, or to give you the HR "
        "permission."))


class PbNewHireProposal(models.Model):
    _name = 'pb.newhire.proposal'
    _inherit = ['biz.approval.proposal.mixin']
    _description = 'Proposed new hire'

    _approval_process_key = NEWHIRE_PROCESS_KEY
    _proposal_prefix = 'NEW'
    _proposal_gate_groups = NEWHIRE_GROUPS
    _proposal_kind_labels = {
        'employee': 'Add somebody to the payroll',
        'contract': 'Give somebody a contract',
    }

    # ------------------------------------------------------- kind labels, translated
    def _proposal_kind_label(self, kind=None):
        key = kind or self.kind
        if key in KIND_WORDS:
            return self.env._(KIND_WORDS[key])
        return super()._proposal_kind_label(kind)

    @api.model
    def _approval_capabilities(self):
        caps = super()._approval_capabilities()
        caps['kinds'] = [dict(row, label=self.env._(KIND_WORDS[row['key']]))
                         if row.get('key') in KIND_WORDS else row
                         for row in caps.get('kinds') or []]
        return caps

    _proposal_fact_specs = {
        'wage': {'type': 'decimal', 'label': 'Monthly pay'},
        'has_bank': {'type': 'bool', 'label': 'Bank details given'},
        'contract_type': {'type': 'char', 'label': 'Kind of contract'},
    }

    # ------------------------------------------------------------ the rows
    _PERSON_WORDS = {
        'name': 'Name', 'job_title': 'Job title',
        'work_email': 'Work email', 'work_phone': 'Work phone',
        'wage': 'Monthly pay', 'date_start': 'Starts',
        'date_end': 'Ends', 'bank_name': 'Bank',
        'account_holder': 'Account holder',
    }
    _PICKED = {'job_id': ('hr.job', 'Job'),
               'department_id': ('hr.department', 'Team'),
               'country_id': ('res.country', 'Country'),
               'employee_id': ('hr.employee', 'Person'),
               'struct_id': ('hr.payroll.structure', 'Salary structure'),
               'structure_type_id': ('hr.payroll.structure.type',
                                     'Kind of contract'),
               'resource_calendar_id': ('resource.calendar',
                                        'Working hours')}

    def _proposal_rows(self):
        self.ensure_one()
        values = (self.payload() or {}).get('values') or {}
        rows = []
        for key, label in self._PERSON_WORDS.items():
            if values.get(key) not in (None, '', False):
                rows.append((_(label), '', values[key]))
        # FS-16: the account number is shown by its last four digits only;
        # the bank change that follows shows it in full to its approver.
        digits = ''.join(ch for ch in str(values.get('account_number') or '')
                         if ch.isdigit())
        if digits:
            rows.append((_('Account number'), '', '•••• ' + digits[-4:]))
        for key, (model, label) in self._PICKED.items():
            if values.get(key):
                rows.append((_(label), '',
                             self._row_label(model, values[key])))
        if values.get('with_contract'):
            rows.append((_('And a contract straight away'), '', _('Yes')))
        if values.get('activate'):
            rows.append((_('Contract starts in force'), '', _('Yes')))
        return rows

    # --------------------------------------------------------- the applies
    def _apply_employee(self):
        payload = self.payload()
        Wizard = self.env['pb.people.onboard.wizard']
        values = dict(payload.get('values') or {})
        # FS-16: the bank details are sent by THIS request, proposed by the
        # person who asked for the hire (never by whoever approved it), so
        # the second-person rule of bank changes counts the right person.
        bank = Wizard._pb_bank_entered(values)
        for key in Wizard.BANK_KEYS:
            values.pop(key, None)
        answer = Wizard.with_context(**{NEWHIRE_WRITE: True}).create_employee(values)
        if answer.get('error') and not answer.get('employee_id'):
            raise UserError(answer['error'])
        if bank and answer.get('employee_id'):
            emp = self.env['hr.employee'].browse(int(answer['employee_id']))
            outcome = Wizard._pb_send_bank(emp, bank, self.user_id or self.env.user)
            Wizard._pb_bank_note(emp, outcome)
            answer = dict(answer, bank=outcome)
        return answer

    def _apply_contract(self):
        payload = self.payload()
        answer = self.env['pb.people.contract.wizard'].with_context(
            **{NEWHIRE_WRITE: True}).create_contract(payload.get('values')
                                                     or {})
        if answer.get('error') and not answer.get('contract_id'):
            raise UserError(answer['error'])
        return answer

    # ------------------------------------------------------------- the seed
    @api.model
    def _approval_seed_default(self, company):
        Seed = self.env['biz.approval.seed']
        Seed.fill_role_from_group(company, 'hr_lead', ('hr.group_hr_manager',))
        return Seed.lay(
            company, NEWHIRE_PROCESS_KEY, 'New people and first contracts',
            route(role_step(_('HR lead'), 'hr_lead')),
            binding_note='The route adding somebody to the payroll follows.',
            model_name='pb.newhire.proposal',
            role_keys=('hr_lead',),
            reason='Set up when new-hire approvals were switched on')


class ResCompanyNewHireSeed(models.Model):
    _inherit = 'res.company'

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        for company in companies:
            try:
                self.env['pb.newhire.proposal']._approval_seed_default(company)
            except Exception:   # noqa: BLE001 — a company is still created
                _logger.exception('new hire: %s has no route yet', company.name)
        return companies


def seed_all(env):
    done = 0
    for company in env['res.company'].sudo().search([], order='id'):
        try:
            if env['pb.newhire.proposal']._approval_seed_default(company):
                done += 1
        except Exception:       # noqa: BLE001 — an upgrade must not die here
            _logger.exception('new hire: %s has no route yet', company.name)
    return done


def post_init_hook(env):
    seed_all(env)
