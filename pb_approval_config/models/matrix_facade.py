# -*- coding: utf-8 -*-
"""`pb.approval.matrix` — the only server surface the configuration screens use.

An `AbstractModel` facade in the shape `pb.group.room` and `pb.decision.room`
established: `@api.model` reads, a SERVER-SIDE gate that is the boundary, a cap
on every list a caller controls, and `_safe()` around any figure that may fail
on its own so one broken number never takes a screen down.

WHAT IT IS NOT. It holds no authority of its own. Every rule about who may
publish, whether a route resolves, whether a seat is ambiguous and whether a
warning has been confirmed lives in `biz.approval.engine`, and this file calls
it. The facade's whole job is to SHAPE: to turn the engine's records into the
rows a screen draws, in words a person reads, and to turn a screen's answer
back into the engine's own call.

SCOPE KEYS. The engine never parses a scope key (ledger AM2); this module mints
them. A key is the chosen narrowings joined most-specific-first in one canonical
order — ``scheme:<id>|division:<id>`` — with the empty string meaning the whole
company. The division level is added here for EVERY process, because a division
is a Payobook idea that no single business object owns; anything narrower comes
from the business object's own `_approval_scope_options`.
"""

import logging

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.biz_approval_workflow.models.seed_helper import NO_APPROVAL_NAME
from odoo.addons.pb_group.models.pb_grouping import groupings_on

from . import setup_rails as R

_logger = logging.getLogger(__name__)

CONFIG_GROUP = 'biz_approval_workflow.group_approval_config'
PUBLISH_GROUP = 'biz_approval_workflow.group_approval_publish'
ADMIN_GROUP = 'biz_approval_workflow.group_approval_admin'

#: Caps on anything a caller controls — this facade is reachable over JSON-RPC.
MAX_ROWS = 400
MAX_PEOPLE = 60
MAX_HISTORY = 60
MAX_TEXT = 240

#: The order the levels of a scope key are joined in. Most specific first, so
#: a narrower binding sorts before a wider one and the engine's rank walk means
#: what it looks like it means.
SCOPE_ORDER = ['scheme', 'division']


def _clip(text, size=MAX_TEXT):
    return (text or '')[:size]


def _policy_label(definition, key):
    d = D.normalise(definition)
    sg = d['safeguards']
    rules = sg.get('approval_rules')
    if not rules and key == 'records_bank':
        return _('Second person')
    if not any(s['kind'] not in ('fast', 'notify') for s in d['steps']):
        return _('None')
    if not rules:
        if sg.get('self_exception', {}).get('enabled') or sg['repeated'] != 'different':
            return _('Custom')
        if not sg['independent'] and key in ('remote_work', 'correction', 'leave', 'job_change'):
            return _('Custom')
        return _('Strict') if sg['independent'] else _('Flexible')
    if (rules['exceptions'] or rules['reason'] or rules['notify'] or sg['repeated'] != 'different'
            or (rules['personal'] and not rules['prepared'])):
        return _('Custom')
    return _('Flexible') if rules['personal'] else (_('Balanced') if rules['prepared'] else _('Strict'))


def _preset_rows():
    """The routes somebody can start from instead of a blank page.

    Held in Python rather than as data records because a preset is a piece of
    COPY plus a definition document: it needs `_t()`, and there is no useful
    thing to do with it in the database between one press and the draft it
    creates.
    """
    def role(key, role_key, title, kind='approve', scope='company'):
        return {'key': key, 'kind': kind, 'title': title,
                'who': {'mode': 'role', 'role': role_key, 'scope': scope},
                'min_amount': 0, 'condition': None}

    def manager(key, title):
        return {'key': key, 'kind': 'review', 'title': title,
                'who': {'mode': 'manager'}, 'min_amount': 0, 'condition': None}

    def wrap(steps, tiers=None):
        return {'schema_version': D.SCHEMA_VERSION, 'steps': steps,
                'tiers': tiers or {'enabled': False, 'fact': None},
                'safeguards': D.default_safeguards()}

    return [
        {'key': 'officer',
         'title': _('Officer, then HR, then Finance'),
         'sub': _('The classic payroll chain. One person at each step.'),
         'route': [_('Payroll manager'), _('HR lead'), _('Finance approver')],
         'definition': wrap([
             role('s1', 'payroll_mgr', _('Payroll check'), kind='review'),
             role('s2', 'hr_lead', _('HR lead review'), kind='review',
                  scope='area'),
             role('s3', 'finance', _('Finance approval')),
         ])},
        {'key': 'mgr_hr',
         'title': _('Manager, then HR'),
         'sub': _('For requests about one person: their manager first, then '
                  'HR.'),
         'route': [_('Their manager'), _('HR lead')],
         'definition': wrap([
             manager('s1', _('Manager review')),
             role('s2', 'hr_lead', _('HR approval'), scope='area'),
         ])},
        # A JOINT STEP NEEDS TWO PEOPLE TO BE A JOINT STEP AT ALL, and a
        # preset cannot know who they are. Naming a responsibility held by a
        # GROUP is the only shape that is complete the moment it is created:
        # the reader chooses the signatories once, in People & backups, and
        # every route that needs them follows. A preset that started with an
        # empty list would open the builder already showing errors.
        {'key': 'joint',
         'title': _('Joint sign-off'),
         'sub': _('Everybody on the bank mandate has to approve. For bank '
                  'files and money leaving the company.'),
         'route': [_('Everybody on the bank mandate')],
         'definition': wrap([{
             'key': 's1', 'kind': 'joint', 'title': _('Joint sign-off'),
             'who': {'mode': 'role', 'role': 'signatory', 'scope': 'company'},
             'min_amount': 0, 'condition': None,
         }])},
        {'key': 'tiers',
         'title': _('Route by amount'),
         'sub': _('Small amounts stay light; big amounts bring in more '
                  'people.'),
         'route': [_('HR lead'), _('Finance approver, above an amount'),
                   _('Country director, above a bigger one')],
         'definition': wrap([
             role('s1', 'hr_lead', _('HR lead review'), kind='review',
                  scope='area'),
             dict(role('s2', 'finance', _('Finance approval')),
                  min_amount=300000000),
             dict(role('s3', 'director', _('Director sign-off')),
                  min_amount=600000000),
         ], tiers={'enabled': True, 'fact': 'amount'})},
        {'key': 'four',
         'title': _('Four eyes on a setup change'),
         'sub': _('The person who made a change never approves it.'),
         'route': [_('Payroll manager'), _('Scheme owner')],
         'definition': wrap([
             role('s1', 'payroll_mgr', _('Independent review'), kind='review'),
             role('s2', 'scheme_owner', _('Owner approval')),
         ])},
        {'key': 'blank',
         'title': _('Start blank'),
         'sub': _('Build the route step by step.'),
         'route': [],
         'definition': wrap([])},
    ]



def _route_words(env, issues):
    """GROUPINGS P4 (GQ15): the engine's checks speak English (pure module,
    no `_()`); the ones a person meets on a step that looks at a grouping
    are given here in the reader's language, by code. Every other message
    is passed on as it was (a general translation is an open item)."""
    _ = env._
    words = {
        'no_grouping': _("Choose which grouping this step looks at."),
        'unknown_grouping': _("That grouping was put away. Choose another."),
        'groupings_off': _("Groupings are not switched on, so this step "
                           "cannot look at one. Choose another way."),
    }
    return [dict(i, message=words[i['code']])
            if isinstance(i, dict) and i.get('code') in words else i
            for i in issues or []]

class PbApprovalMatrix(models.AbstractModel):
    _name = 'pb.approval.matrix'
    _description = 'Approval Matrix screen data'

    # ================================================================= gates
    @api.model
    def _safe(self, fn, default=None):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            _logger.debug('Approval Matrix figure failed: %s', exc)
            return default

    @api.model
    def _is_admin(self):
        user = self.env.user
        return (self.env.su or user._is_admin()
                or self._safe(lambda: user.has_group(ADMIN_GROUP),
                              default=False))

    @api.model
    def _can_config(self):
        return (self._is_admin()
                or self._safe(lambda: self.env.user.has_group(CONFIG_GROUP),
                              default=False))

    @api.model
    def _can_publish(self):
        return (self._is_admin()
                or self._safe(lambda: self.env.user.has_group(PUBLISH_GROUP),
                              default=False))

    @api.model
    def _require_config(self):
        if not self._can_config():
            raise AccessError(_(
                "You can take part in approvals, but setting them up is "
                "somebody else's job. Ask whoever looks after approvals."))
        return True

    # ---------------------------------------------------------- the company
    @api.model
    def _company(self, company_id=None):
        """The company a screen is about.

        `self.env.user.company_id` and never `self.env.company`: the second one
        follows whatever is ticked in the top bar, which is not a decision
        anybody made about this screen.
        """
        if company_id:
            company = self.env['res.company'].browse(int(company_id)).exists()
            if not company:
                raise UserError(_("That company no longer exists."))
            if not self.env.su \
                    and company.id not in self.env.user.company_ids.ids:
                raise AccessError(_("You cannot see that company."))
            return company
        return self.env.user.company_id

    @api.model
    def _engine(self):
        return self.env['biz.approval.engine']

    # ------------------------------------- LEAVESETUP P1: managed routes
    #: A binding of a route another screen owns (`managed_by`) is invisible
    #: here: no row, list, picker or count of this screen is built from one.
    UNMANAGED = [('workflow_id.managed_by', '=', False)]

    @api.model
    def _refuse_managed(self, workflow):
        """A route another screen owns is changed there, never here."""
        if workflow and workflow.sudo().managed_by:
            raise UserError(_("This route is set from Leave set-up."))
        return True

    # ------------------------------------- LEAVESETUP P2: the Time off row
    #: The page that sets who approves leave (pb_leave_setup). Named, never
    #: imported: this module does not depend on it.
    LEAVE_SET_UP = 'pb_leave_setup.action_pb_leave_set_up'

    @api.model
    def _leave_on_paths(self, company):
        """Does this company's leave follow its approval paths (Leave set-up,
        `res.company.pb_lp_adopted`)? False when that module is not here."""
        return bool('pb_lp_adopted' in company._fields
                    and company.sudo().pb_lp_adopted)

    @api.model
    def _refuse_leave_on_paths(self, company, process):
        """Leave of a company on its approval paths is set on Leave set-up:
        no new route and no route for one place here (a place's route would
        outrank every path, FACTS §3)."""
        if process.key == 'leave' and self._leave_on_paths(company):
            raise UserError(_("This route is set from Leave set-up."))
        return True

    @api.model
    def _leave_set_up_row(self, company):
        """The Time off row's door to Leave set-up: for a company on its
        paths, a summary that replaces the builder; for any other, a quiet
        link beside the row as it is today."""
        if 'pb.leave.path.use' not in self.env or not self.env.ref(
                self.LEAVE_SET_UP, raise_if_not_found=False):
            return {}
        door = {'xmlid': self.LEAVE_SET_UP, 'step': 'approve'}
        if not self._leave_on_paths(company):
            return {'leave_set_up': {
                'managed': False, 'line': '', 'door': door,
                'label': _("Kinds of leave and approval paths")}}
        groups = self.env['pb.leave.path.use'].sudo()._read_group(
            [('company_id', '=', company.id),
             ('leave_type_id.active', '=', True)], ['path_id'])
        count = len(groups)
        line = (_("Set on Leave set-up · 1 approval path in use")
                if count == 1 else
                _("Set on Leave set-up · %s approval paths in use", count))
        return {'leave_set_up': {'managed': True, 'line': line, 'door': door,
                                 'label': _("Open Leave set-up")},
                'route_labels': [line], 'workflow_id': 0, 'bulk': 'managed',
                'version': '', 'fast': False,
                'needs_people': 0, 'status': 'live', 'exceptions': 0,
                'sub': ''}

    # ============================================================= the grid
    @api.model
    def get_matrix(self, company_id=None):
        """Every process, its route in words, and whether it is in use."""
        self._require_config()
        company = self._company(company_id)
        Process = self.env['biz.approval.process'].sudo()
        Binding = self.env['biz.approval.binding'].sudo()
        processes = Process.search([], limit=MAX_ROWS)
        bindings = Binding.search([('company_id', '=', company.id),
                                   ('active', '=', True)] + self.UNMANAGED)
        by_process = {}
        for binding in bindings:
            by_process.setdefault(binding.process_id.id, []).append(binding)

        labels = Process._area_labels()
        areas, index = [], {}
        for key, label in labels.items():
            entry = {'key': key, 'name': label,
                     'icon': Process.AREA_ICONS.get(key, 'inbox'), 'rows': []}
            areas.append(entry)
            index[key] = entry

        attention = []
        platform = R.is_platform_person(self.env)
        for process in processes:
            if not platform and process.key in R.PLATFORM_HELD_PROCESSES:
                # UPDATES P6 — the platform's own row is not a client's.
                continue
            row = self._matrix_row(company, process,
                                   by_process.get(process.id) or [])
            index.setdefault(process.area or 'other', areas[-1])['rows'].append(
                row)
            if row['status'] == 'needs':
                attention.append(row)

        return {
            'company_id': company.id,
            'company_name': company.name,
            'can_publish': self._can_publish(),
            'other_decisions': self._other_decisions(company),
            'can_publish_other': self._can_publish_other(),
            'areas': [a for a in areas if a['rows']],
            'attention': {'count': len(attention),
                          'rows': [r['process_key'] for r in attention]},
            'presets': [{'key': p['key'], 'title': p['title'],
                         'sub': p['sub'], 'route': p['route']}
                        for p in _preset_rows()],
        }

    def _matrix_row(self, company, process, bindings):
        """One row: what it is, who decides it, where, and how ready it is."""
        default = next((b for b in bindings if not (b.scope_key or '')), None)
        narrower = [b for b in bindings if (b.scope_key or '')]
        binding = default or (narrower[0] if narrower else None)
        workflow = binding.workflow_id if binding else \
            self.env['biz.approval.workflow'].sudo().search(
                [('company_id', '=', company.id),
                 ('process_id', '=', process.id),
                 ('managed_by', '=', False)], limit=1)
        published = workflow.published_version_id if workflow else None
        draft = workflow.draft_version_id if workflow else None
        version = published or draft

        if not process.connected and process.covered_by_key:
            # ANOTHER ROW ALREADY ANSWERS THIS ONE. Saying "Not connected yet"
            # would say nobody is checking it, about something somebody is.
            status = 'covered'
        elif not process.connected:
            status = 'soon'
        elif published:
            status = 'needs' if self._gap_count(published) else 'live'
        elif workflow:
            status = 'draft'
        else:
            status = 'draft'

        route = list((version.route_labels or []) if version else [])
        if version and not route:
            route = [_('Nothing is checked')]

        if status == 'covered':
            applies = _('Decided with %s', process.covered_by_name or '')
        elif binding and binding.scope_key:
            applies = binding.scope_label or _('one part of the business')
        elif binding:
            applies = _('%s — everywhere', company.name)
        else:
            applies = _('Not set up yet')
        sub = ''
        if narrower:
            sub = _('%s exception', len(narrower)) if len(narrower) == 1 \
                else _('%s exceptions', len(narrower))
        if binding and binding.mode == 'paused':
            sub = _('Paused — nothing new is accepted')

        fast = bool(version and any(
            s['kind'] == 'fast' for s in D.normalise(
                version.definition)['steps']))
        if fast and process.key == 'records_bank' and not (
                version.definition.get('safeguards') or {}).get('approval_rules'):
            fast = False
            route = [_('A second person is still required. Add an approval step.')]
        # WHETHER "SWITCH APPROVAL OFF FOR ALL OF THESE" CAN TAKE THIS ROW.
        # Empty means yes; anything else is the reason it is left alone, which
        # the review drawer says in words rather than hiding the row.
        if status == 'covered':
            bulk = 'covered'
        elif not process.connected:
            bulk = 'soon'
        elif fast and published:
            bulk = 'fast'
        else:
            bulk = ''

        row = {
            'process_key': process.key,
            'name': process.name,
            'area': process.area or 'other',
            'icon': process._area_icon(),
            'status': status,
            'covered_by': process.covered_by_name or '',
            'route_labels': route,
            'safeguard': _policy_label(version.definition, process.key) if version else '',
            'applies': applies,
            'sub': sub,
            'version': (_('v%s', version.revision) if published
                        else (_('Draft') if version else '')),
            'fast': fast,
            'bulk': bulk,
            'exceptions': len(narrower),
            'money': bool(process.money),
            'connected': bool(process.connected),
            'workflow_id': workflow.id if workflow else 0,
            'needs_people': self._gap_count(published) if published else 0,
        }
        if process.key == 'leave':
            row.update(self._leave_set_up_row(company))
            if (row.get('leave_set_up') or {}).get('managed'):
                choice = self._engine()._local_choice(company, 'leave_paths')
                row['safeguard'] = choice.title() if choice else _('Leave paths')
        return row

    def _can_publish_other(self):
        # These switches span modules. Require both approval publishing
        # and access management, as held by the tenant administrator.
        return self._can_publish() and (self._bulk_editor() or (
            'pb.access' in self.env and self.env['pb.access'].can_manage()))

    def _other_decisions(self, company):
        """Local approval doors that have no workflow editor of their own."""
        routes = [
            ('access_profile', 'pb.access.studio.request', _('Access Studio · change a profile')),
            ('access_assign', 'pb.access.studio.request', _('Access Studio · assign a profile')),
            ('access_extra', 'pb.access.studio.request', _('Access Studio · temporary access')),
            ('access_policy', 'pb.access.studio.request', _('Access Studio · change a role policy')),
        ]
        if self._leave_on_paths(company):
            routes.append(('leave_paths', 'pb.leave.path', _('Leave · all guided approval paths')))
        actions = [
            ('warning', 'pb.conduct.case', _('Issue a verbal, written or final warning without a second sign-off')),
            ('dismissal', 'pb.conduct.case', _('Issue a dismissal without a second sign-off')),
            ('balance', 'pb.timeoff', _('Adjust your own leave balance')),
            ('time', 'pb.time.late', _('Decide your own late minutes and suggested overtime')),
            ('flag', 'pb.close.review', _('Waive a flag on your own attendance')),
            ('own_pay', 'pb.money.approval.mixin', _('Hold, release or mark your own salary as paid')),
        ]
        rows = []
        choices = self._engine()._local_choices(company, [r[0] for r in routes + actions])
        for key, model, name in routes + actions:
            if model not in self.env:
                continue
            value = choices.get(key, '')
            rows.append({'key': key, 'name': name, 'value': value, 'saved': value,
                         'route': (key, model, name) in routes})
        return rows

    @api.model
    def publish_other_decision(self, company_id, key, previous, value, reason, confirmed):
        self._require_config()
        self._engine()._require_publish()
        company = self._company(company_id)
        if not self._can_publish_other():
            raise AccessError(_('Ask an administrator who can manage access and publish approval rules.'))
        if confirmed is not True or not isinstance(reason, str) or not _clip(reason).strip():
            raise UserError(_('Confirm the change and say why you need it.'))
        self.env.cr.execute('SELECT id FROM res_company WHERE id = %s FOR UPDATE', [company.id])
        row = next((r for r in self._other_decisions(company) if r['key'] == key), None)
        if not row or row['saved'] != previous or previous == value:
            raise UserError(_('Refresh the page and check the current setting.'))
        permitted = ('strict', 'balanced', 'flexible') if row['route'] else ('deny', 'allow')
        if value not in permitted:
            raise UserError(_('Choose one of the options shown.'))
        self.env['ir.config_parameter'].sudo().set_param(
            'pb.approval.choice.%d.%s' % (company.id, key), value)
        if key == 'leave_paths':
            self.env['pb.leave.path'].sudo().search([
                ('company_id', '=', company.id), ('workflow_id', '!=', False)])._lp_publish()
        self.env['biz.approval.event']._log(
            'published', _('%(name)s changed to %(value)s.', name=row['name'], value=value),
            company=company, payload={'key': key, 'previous': previous, 'value': value,
                                      'reason': _clip(reason)})
        return True

    def _gap_count(self, version):
        """How many places this published route cannot find a person for."""
        if not version:
            return 0
        scan = self._safe(
            lambda: self._engine().coverage_scan(version.id),
            default={'ran': False, 'rows': []})
        if not (scan or {}).get('ran'):
            return 0
        return sum(1 for row in scan['rows'] if row['issues'])

    # ======================================================= one workflow
    @api.model
    def create_workflow(self, preset_key, process_key, company_id=None,
                        name=None):
        """Start a draft from a preset. Nothing is published by doing this."""
        self._require_config()
        company = self._company(company_id)
        process = self.env['biz.approval.process']._by_key(process_key)
        if not process:
            raise UserError(_("That kind of request is not in the list."))
        R.check_process(self.env, process)
        self._refuse_leave_on_paths(company, process)
        preset = next((p for p in _preset_rows() if p['key'] == preset_key),
                      None)
        if not preset:
            raise UserError(_("That starting point is no longer offered."))
        # New routes start strict. Leave every existing version untouched.
        preset['definition']['safeguards']['approval_rules'] = {
            'prepared': False, 'personal': False, 'reason': False, 'notify': 0, 'exceptions': []}
        workflow = self.env['biz.approval.workflow'].create({
            'name': _clip(name) or '%s — %s' % (process.name, preset['title']),
            'company_id': company.id,
            'process_id': process.id,
            'owner_user_id': self.env.uid,
        })
        version = self.env['biz.approval.workflow.version'].create({
            'workflow_id': workflow.id,
            'revision': 1,
            'status': 'draft',
            'definition': preset['definition'],
        })
        self.env['biz.approval.event']._log(
            'binding_changed',
            _("%(who)s started \"%(name)s\" as a draft",
              who=self.env.user.name, name=workflow.name),
            company=company, workflow=workflow)
        return {'workflow_id': workflow.id, 'version_id': version.id}

    @api.model
    def get_workflow(self, workflow_id):
        """Everything the builder needs for one route, in one round trip."""
        self._require_config()
        workflow = self.env['biz.approval.workflow'].browse(int(workflow_id))
        workflow.check_access('read')
        if not workflow.exists():
            raise UserError(_("That workflow no longer exists."))
        R.check_process(self.env, workflow.sudo().process_id)
        # opening a route here starts a draft of it: never one another
        # screen owns (LEAVESETUP P1)
        self._refuse_managed(workflow)
        draft = workflow.draft_version_id
        if not draft:
            draft = workflow.action_new_draft()
        published = workflow.published_version_id
        process = workflow.process_id
        payload = {
            'workflow': {
                'id': workflow.id,
                'name': workflow.name,
                'process_key': process.key,
                'process_name': process.name,
                'connected': bool(process.connected),
                'money': bool(process.money),
                'company_id': workflow.company_id.id,
                'company_name': workflow.company_id.name,
                'owner': workflow.owner_user_id.name or '',
            },
            'draft': {
                'version_id': draft.id,
                'draft_revision': draft.draft_revision,
                'revision': draft.revision,
                'definition': D.normalise(draft.definition),
                'summary': draft.summary or '',
            },
            'published': {
                'version_id': published.id,
                'revision': published.revision,
                'definition': D.normalise(published.definition),
                'summary': published.summary or '',
                'route_labels': published.route_labels or [],
            } if published else None,
            'capabilities': self._capabilities(process),
            'scope_options': self._approval_scope_options(process,
                                                          workflow.company_id),
            'bindings': self._binding_rows(workflow),
            'roles': self._role_rows(),
            'route_names': {**self._engine()._naming(draft.definition)[1],
                            **(self._engine()._naming(published.definition)[1] if published else {})},
            'can_publish': self._can_publish(),
            'country_options': self._work_countries(workflow.company_id),
            'country_people': self._country_people(draft.definition, workflow.company_id),
            'example_defaults': self._example_defaults(workflow),
            'policy_people': self._policy_people(workflow, draft),
            'personal_applicable': process.key not in (
                'journal', 'bankfile', 'tenant', 'support', 'setup', 'settings', 'statutory'),
            # INBOX-BULK-BANK (R13 screen twin) — "Can be approved several
            # at once" for this kind, as a switch on the Safeguards step
            'bulk': self._bulk_payload(process),
        }
        if groupings_on(self.env):
            # GROUPINGS P3 — the groupings a role step may look at. Only
            # while the feature is on: with it off the payload is exactly
            # what it always was.
            payload['groupings'] = self._route_groupings(
                [draft.definition, published.definition if published else {}])
        return payload

    def _route_groupings(self, definitions=()):
        """`[{id, name, phrase, icon, main, live}]`: every live grouping
        (the built-in first), plus any a step of these definitions already
        names that is no longer live (so its words still read)."""
        Grouping = self.env['pb.grouping'].sudo()
        live = self._live_groupings()
        named = set()
        for definition in definitions:
            for step in D.normalise(definition or {})['steps']:
                ref = self._step_grouping(step.get('who'))
                if ref:
                    named.add(ref)
        gone = Grouping.with_context(active_test=False).browse(
            sorted(named - set(live.ids))).exists()
        catalogue = {entry['field']: entry for entry in self._safe(
            Grouping._field_catalogue, default=[]) or []}
        return [{
            'id': g.id,
            'name': g._display_name_for_screen(),
            'phrase': g.with_env(self.env)._route_phrase(),
            'icon': ('layers' if g.kind == 'division'
                     else (catalogue.get(g.field_name) or {}).get('icon')
                     or 'tag'),
            'main': g.kind == 'division',
            'work_country': g.field_name == 'payroll_country',
            'live': g in live,
        } for g in live | gone]

    # ------------------------------------- INBOX-BULK-BANK — several at once
    @api.model
    def _bulk_editor(self):
        """Only the tenant administrator changes it (ruling R2's gate)."""
        user = self.env.user
        return bool(self.env.su or self._safe(
            lambda: user.has_group('base.group_system'), default=False))

    @api.model
    def _bulk_payload(self, process):
        process = process.sudo()
        allowed = process._bulk_modes_allowed()
        locked = ''
        if allowed == ['off']:
            locked = _("Money leaves the company with this kind, so each "
                       "one is approved on its own.")
        return {
            'process_key': process.key,
            'mode': process._bulk_mode(),
            'allowed': allowed,
            'locked': locked,
            'confirm_only': allowed == ['off', 'confirm'],
            'can_edit': self._bulk_editor() and len(allowed) > 1,
            'is_admin': self._bulk_editor(),
        }

    @api.model
    def set_bulk_mode(self, process_key, mode):
        """Switch "Can be approved several at once" for one kind: 'off',
        'on' or 'confirm' (with an extra confirmation). Tenant administrator
        only; a payment kind refuses every answer but 'off'; one trail line."""
        if not self._bulk_editor():
            raise AccessError(_("Only your administrator can change this."))
        found = self.env['biz.approval.process']._by_key(process_key or '')
        if not found:
            raise UserError(_("That kind of request is not in the list."))
        # written as the person, so the catalogue's own rails and rights
        # apply (`_by_key` reads under sudo)
        process = self.env['biz.approval.process'].browse(found.id)
        R.check_process(self.env, process)
        if mode not in process._bulk_modes_allowed():
            if process.money and mode != 'off':
                raise UserError(_(
                    "Money leaves the company with \"%s\", so it cannot be "
                    "approved several at once that way.", process.name))
            raise UserError(_("Choose one of the three answers."))
        old = process._bulk_mode()
        if old != mode:
            labels = {
                'off': _("One at a time"),
                'on': _("Several at once"),
                'confirm': _("Several at once, with an extra confirmation"),
            }
            process._set_bulk_mode(mode)
            self.env['biz.approval.event']._log(
                'setting_changed',
                _("%(who)s changed \"%(what)s\": %(old)s → %(new)s",
                  who=self.env.user.name, what=process.name,
                  old=labels[old], new=labels[mode]),
                company=self.env.user.company_id,
                payload={'process_key': process.key, 'setting': 'bulk',
                         'old': old, 'new': mode})
        return self._bulk_payload(process)

    def _capabilities(self, process):
        """What a designer may ask about this kind of request.

        An unconnected process has no business object to ask, so it gets the
        generic set: an amount, who prepared it, and nothing invented.
        """
        model = process.model_name
        if model and model in self.env \
                and getattr(self.env[model], '_approval_process_key', None):
            found = self._safe(
                lambda: self.env[model]._approval_capabilities(), default=None)
            if found:
                return found
        return {
            'facts': {
                'amount': {'type': 'decimal', 'label': _('Amount'),
                           'unit': 'currency'},
            },
            'kinds': [{'key': 'any', 'label': _('Any kind')}],
            'evidence': [],
            'scope_levels': [_('Whole company')],
            'manager_mode': True,
            'generic': True,
        }

    @api.model
    def _approval_scope_options(self, process, company):
        """Where a route for this process may be narrowed to.

        The division level is added for EVERY process, because a division is a
        Payobook idea that no single business object owns. Anything narrower
        (a pay scheme, a kind of run) comes from the object itself, so a module
        that has not signed the adapter contract cannot offer a narrowing it
        could never resolve.
        """
        levels = []
        model = process.model_name if process else None
        if model and model in self.env \
                and getattr(self.env[model], '_approval_process_key', None):
            found = self._safe(
                lambda: self.env[model]._approval_scope_options(company),
                default=[]) or []
            levels += [lvl for lvl in found if isinstance(lvl, dict)]

        if 'pb.division' in self.env:
            divisions = self._safe(
                lambda: self.env['pb.division'].sudo().search(
                    [], limit=MAX_ROWS), default=None)
            options = []
            for division in (divisions or []):
                companies = self._safe(lambda d=division: d.company_ids,
                                       default=None)
                if companies and company not in companies:
                    continue
                options.append({'key': 'division:%s' % division.id,
                                'label': division.name})
            if options:
                # GROUPINGS P4: with groupings on, the level is the built-in
                # grouping's name ("Departments"), never "Division".
                label = _('Division')
                if groupings_on(self.env):
                    builtin = self.env['pb.grouping'].sudo().search(
                        [('kind', '=', 'division')], limit=1)
                    label = (builtin.with_env(self.env)
                             ._display_name_for_screen() if builtin
                             else _('Departments'))
                levels.append({'level': 'division', 'label': label,
                               'options': options})

        order = {name: n for n, name in enumerate(SCOPE_ORDER)}
        levels.sort(key=lambda lvl: order.get(lvl.get('level'), 99))
        return levels

    @api.model
    def scope_key_for(self, parts):
        """Join chosen narrowings into the one key a binding carries."""
        chosen = {}
        for part in (parts or []):
            if not part or ':' not in part:
                continue
            chosen[part.split(':', 1)[0]] = part
        ordered = [chosen[name] for name in SCOPE_ORDER if name in chosen]
        ordered += [v for k, v in sorted(chosen.items())
                    if k not in SCOPE_ORDER]
        return '|'.join(ordered)

    def _binding_rows(self, workflow):
        rows = []
        bindings = self.env['biz.approval.binding'].sudo().search([
            ('workflow_id', '=', workflow.id), ('active', '=', True)])
        for binding in bindings:
            rows.append({
                'id': binding.id,
                'scope_key': binding.scope_key or '',
                'label': binding.scope_label
                or (workflow.company_id.name if not binding.scope_key
                    else binding.scope_key),
                'kind_key': binding.kind_key or 'any',
                'mode': binding.mode,
                'paused': binding.mode == 'paused',
            })
        return rows

    def _role_rows(self):
        rows = []
        platform = R.is_platform_person(self.env)
        for role in self.env['biz.approval.role'].sudo().search([]):
            if not platform and role.key in R.PLATFORM_HELD_ROLES:
                continue
            rows.append({
                'key': role.key, 'name': role.name,
                'description': role.description or '',
                'fallback': bool(role.fallback_to_company),
                'pool': bool(role.is_pool),
            })
        return rows

    def _work_countries(self, company):
        employees = self.env['hr.employee'].sudo()
        if 'payroll_country' not in employees._fields:
            return []
        codes = [code for (code,) in employees._read_group(
            [('active', '=', True), ('company_id', '=', company.id), ('payroll_country', '!=', False)],
            ['payroll_country'], [])]
        return self.env['res.country'].sudo().search_read([('code', 'in', codes)], ['code', 'name'], order='name')

    def _country_people(self, definition, company):
        ids = {uid for step in D.decision_steps(definition)
               if step['who'].get('mode') == 'country' and isinstance(step['who'].get('countries'), dict)
               for uid in step['who']['countries'].values() if type(uid) is int}
        return self.env['res.users'].sudo().search_read(
            [('id', 'in', list(ids)), ('company_ids', 'in', company.id)], ['name'])

    def _policy_people(self, workflow, draft):
        named = R.definition_user_ids(draft.definition) | {self.env.uid}
        domain = [('company_ids', 'in', workflow.company_id.ids), ('share', '=', False),
                  ('active', '=', True), ('login', 'not in', list(R.recovery_logins(self.env)))]
        Users = self.env['res.users'].sudo()
        users = Users.search(domain + [('id', 'in', list(named))]) | Users.search(
            domain, order='name', limit=100)
        return [{'id': u.id, 'name': u.name} for u in users.sorted('name')]

    def _example_defaults(self, workflow):
        """Facts to start "Try an example" with, so it says something at once."""
        return {
            'company_id': workflow.company_id.id,
            'currency_id': workflow.company_id.currency_id.id,
            'currency_name': workflow.company_id.currency_id.name or '',
            'submitter_uid': self.env.uid,
            'scope_keys': [''],
            'scope_label': workflow.company_id.name,
            'amount': 0.0,
            'facts': {},
        }

    # ------------------------------------------------------------- editing
    @api.model
    def save_draft(self, version_id, expected_draft_revision, definition,
                   meta=None):
        """Write a draft. Saving a draft never publishes anything."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('write')
        if not version.exists():
            raise UserError(_("That draft no longer exists."))
        R.check_process(self.env, version.sudo().workflow_id.process_id)
        self._refuse_managed(version.sudo().workflow_id)
        if version.status != 'draft':
            raise UserError(_(
                "That version is in use and cannot be changed. Start a new "
                "draft instead."))
        if expected_draft_revision is not None \
                and int(expected_draft_revision) != version.draft_revision:
            raise UserError(_(
                "This workflow changed while you were editing. Reload to see "
                "the latest."))
        if not isinstance(definition, dict):
            raise UserError(_("That workflow could not be read."))
        # GROUPINGS P3: a step that looks at a grouping is written only
        # while the feature is on (a route already published keeps running).
        if not groupings_on(self.env) and any(
                (step.get('who') or {}).get('scope') == 'grouping'
                for step in D.normalise(definition)['steps']):
            raise UserError(_(
                "Groupings are not switched on for this database yet."))

        checks = D.validate(definition,
                            self._capabilities(version.workflow_id.process_id),
                            env=self.with_company(version.company_id).env)
        version.write({'definition': D.normalise(definition)})
        name = (meta or {}).get('name')
        if name and _clip(name) != version.workflow_id.name:
            version.workflow_id.write({'name': _clip(name)})
        version.invalidate_recordset(['summary', 'route_labels',
                                      'draft_revision'])
        return {
            'draft_revision': version.draft_revision,
            'summary': version.summary or '',
            'route_labels': version.route_labels or [],
            'errors': _route_words(self.env, checks['errors']),
            'warnings': checks['warnings'],
        }

    @api.model
    def preview(self, version_id, example=None):
        """Run the route against made-up facts. Writes nothing, sends nothing."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('read')
        R.check_process(self.env, version.sudo().workflow_id.process_id)
        ctx = dict(example or {})
        workflow = version.workflow_id
        ctx.setdefault('company_id', workflow.company_id.id)
        ctx.setdefault('currency_id', workflow.company_id.currency_id.id)
        ctx.setdefault('process_key', workflow.process_id.key)
        ctx.setdefault('submitter_uid', self.env.uid)
        capabilities = self._capabilities(workflow.process_id)
        ctx.setdefault('fact_labels', {
            key: (spec or {}).get('label') or key
            for key, spec in (capabilities.get('facts') or {}).items()})
        ctx['company_id'] = workflow.company_id.id
        steps = D.normalise(version.definition)['steps']
        company = workflow.company_id
        employee = self._example_employee(company, ctx)
        code = getattr(employee, 'payroll_country', False) or ctx.get('work_country') or False
        ctx['facts'] = dict(ctx.get('facts') or {})
        ctx['manager_uids'] = employee.parent_id.user_id.ids
        ctx['skip_manager_uids'] = employee.parent_id.parent_id.user_id.ids
        ctx['subject_uids'] = employee.user_id.ids
        # Keep this example independent of the login editing the workflow.
        if 'example_sender' in ctx:
            sender = int(ctx.get('example_sender') or 0)
            ctx['submitter_uid'] = sender
            ctx['maker_uids'] = [sender] if sender else []
        if ctx.get('example_subject'):
            ctx['subject_uids'] = [int(ctx['example_subject'])]
        if workflow.process_id.key == 'records_bank' and not (
                version.definition.get('safeguards') or {}).get('approval_rules'):
            ctx['legacy_bank'] = True
        if any(step['who'].get('mode') == 'country' for step in steps):
            ctx['facts'].update(approval_work_country={'value': code},
                                approval_country_employee={'value': employee.id or False})
        if any(self._step_grouping(step['who']) for step in steps):
            ctx['facts'].update(self._engine()._grouping_unit_facts(version.definition, employee))
            # Resolve the country unit directly. A country is not a sample person.
            if not employee and code and groupings_on(self.env):
                units = ctx['facts']['approval_unit_keys']['value']
                for ref in units:
                    group = self.env['pb.grouping'].sudo().browse(int(ref)).exists()
                    if group and group.field_name == 'payroll_country':
                        key = group._value_key('payroll_country', code)
                        unit = group.unit_ids.filtered(lambda u: u.active and key in u.value_ids.mapped('key'))[:1]
                        if unit:
                            units[ref] = {'key': 'unit:%s' % unit.id, 'label': unit.name}
        ctx['choose_employee'] = not employee
        result = self._engine().preview(version.id, ctx)
        result['summary'] = version.summary or result.get('summary') or ''
        return result

    def _example_domain(self, company, ctx):
        domain = [('company_id', '=', company.id), ('active', '=', True)]
        if 'work_country' in ctx and 'payroll_country' in self.env['hr.employee']._fields:
            domain.append(('payroll_country', '=', ctx['work_country'] or False))
        return domain

    @api.model
    def example_people(self, version_id, country=None, term=''):
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(int(version_id))
        version.check_access('read')
        R.check_process(self.env, version.workflow_id.process_id)
        ctx = {} if country is None else {'work_country': country}
        domain = self._example_domain(version.workflow_id.company_id, ctx)
        if term:
            domain.append(('name', 'ilike', str(term).strip()[:80]))
        return self.env['hr.employee'].sudo().search_read(domain, ['name'], order='name, id', limit=100)

    def _example_employee(self, company, ctx):
        Employee = self.env['hr.employee'].sudo()
        if ctx.get('example_subject'):
            return Employee.search(self._example_domain(company, ctx) +
                                   [('user_id', '=', int(ctx['example_subject']))], limit=1)
        if not ctx.get('employee_id'):
            return Employee
        found = Employee.search(self._example_domain(company, ctx) +
                                [('id', '=', int(ctx['employee_id']))], limit=1)
        if not found:
            raise UserError(_("Choose an employee in this country of work."))
        return found

    # ------------------------------------- GROUPINGS P3: the step picker
    def _grouping_who(self, who):
        """A picker's `who`, checked: (role, grouping) or a refusal."""
        if not groupings_on(self.env):
            raise UserError(_(
                "Groupings are not switched on for this database yet."))
        who = who if isinstance(who, dict) else {}
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', who.get('role') or '')], limit=1)
        grouping = self.env['pb.grouping'].sudo().browse(
            self._step_grouping(who)).exists()
        if not role or not grouping or not grouping.active \
                or grouping.state != 'live':
            raise UserError(_("Choose which grouping this step looks at."))
        return role, grouping

    @api.model
    def grouping_step_preview(self, company_id, who, employee_id=None):
        """"This step would go to", for a step the picker is still editing:
        one row per unit (`via` unit / company / gap / empty), and — for
        "Try a person" — where that person's request would go."""
        self._require_config()
        company = self._company(company_id)
        role, grouping = self._grouping_who(who)
        if grouping.kind == 'field':
            # new values on employee records become units (D3), as the
            # People & backups grid does when it opens
            self._safe(grouping.sync_units, default=None)
        engine = self._engine()
        step = {'who': {'mode': 'role', 'role': role.key,
                        'scope': 'grouping', 'grouping': grouping.id}}
        rows = engine._grouping_step_rows(step, company)
        person = None
        if employee_id:
            employee = self.env['hr.employee'].sudo().search([
                ('id', '=', int(employee_id)), ('active', '=', True),
                ('company_id', '=', company.id)], limit=1)
            if employee:
                facts = engine._grouping_unit_facts({'steps': [step]},
                                                    employee)
                people, issue = engine._resolve_step_people(
                    step, {'facts': facts}, company,
                    fields.Date.context_today(self))
                unit = (D.fact_value(facts, 'approval_unit_keys') or {}).get(
                    str(grouping.id)) or {}
                person = {
                    'name': employee.name,
                    'unit': unit.get('label') or '',
                    'to': ', '.join(p['name'] for p in people),
                    'via': people[0]['via'] if people else '',
                    'stops': bool(issue and issue.get('level') == 'block'),
                    'msg': (issue or {}).get('msg') or '',
                }
        return {'rows': rows, 'person': person,
                'grouping_id': grouping.id,
                'can_add_grouping': bool(self._safe(
                    self.env['pb.group.room']._can_write, default=False))}

    @api.model
    def grouping_try_options(self, company_id, term=None):
        """People to "Try a person" with: name and job title only (what the
        public employee card shows), active people of this company."""
        self._require_config()
        if not groupings_on(self.env):
            return []
        company = self._company(company_id)
        domain = [('company_id', '=', company.id), ('active', '=', True)]
        if term:
            domain.append(('name', 'ilike', _clip(term)))
        return [{'id': e.id, 'name': e.name or '', 'title': e.job_title or ''}
                for e in self.env['hr.employee'].sudo().search(
                    domain, order='name', limit=12)]

    @api.model
    def check_coverage(self, version_id):
        """Every place this route would apply, and what is missing in each."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('read')
        R.check_process(self.env, version.sudo().workflow_id.process_id)
        for ref in {self._step_grouping(step.get('who'))
                    for step in D.normalise(version.definition)['steps']}:
            grouping = self.env['pb.grouping'].sudo().browse(ref).exists() \
                if ref else None
            if grouping and grouping.kind == 'field':
                # GROUPINGS P3: new values become units before the count
                self._safe(grouping.sync_units, default=None)
        scan = self._engine().coverage_scan(version.id)
        rows = []
        for row in scan.get('rows') or []:
            issues = []
            for issue in row['issues']:
                issues.append({
                    'step': issue.get('step') or '',
                    'msg': issue.get('msg') or '',
                    'fix': self._fix_for(version, row, issue),
                })
            out = {
                'scope_key': row.get('scope_key') or '',
                'label': row.get('label') or '',
                'headcount': row.get('headcount') or 0,
                'issues': issues,
            }
            # GROUPINGS P3: a unit row says which grouping it belongs to, and
            # an unstaffed unit says so quietly. Rows of a route without a
            # grouping step carry neither key, exactly as before.
            if row.get('grouping_id'):
                out['grouping_id'] = row['grouping_id']
            if row.get('note'):
                out['note'] = row['note']
            group = self._coverage_group(out)
            if group:
                out['group'] = group
            rows.append(out)
        return {'ran': bool(scan.get('ran')), 'rows': rows,
                'gaps': sum(1 for r in rows if r['issues'])}

    def _coverage_group(self, row):
        """The grouping a coverage row belongs to, as the reader names it
        ("Departments", "Country of work"). Two units of two groupings can
        share a name ("India"); the row has to say which one it is. '' for
        the whole company, for any other kind of place, and always while
        groupings are off (those rows stay exactly as they were)."""
        if not groupings_on(self.env):
            return ''
        Grouping = self.env['pb.grouping'].sudo()
        grouping = Grouping.browse()
        if row.get('grouping_id'):
            grouping = Grouping.browse(int(row['grouping_id'])).exists()
        elif (row.get('scope_key') or '').startswith('division:'):
            grouping = Grouping.search([('kind', '=', 'division')], limit=1)
        if not grouping:
            return ''
        return self._safe(
            lambda: grouping.with_env(self.env)._display_name_for_screen(),
            default='') or ''

    def _fix_for(self, version, row, issue):
        """The one button that actually mends this gap."""
        for step in D.decision_steps(version.definition):
            who = step.get('who') or {}
            if who.get('mode') != 'role':
                continue
            if (issue.get('step') or '') not in ('', step.get('title')):
                continue
            fix = {'kind': 'assign', 'role_key': who.get('role') or '',
                   'scope_key': row.get('scope_key') or ''}
            if row.get('grouping_id'):
                # GROUPINGS P3: People & backups opens on that grouping
                fix['grouping_id'] = row['grouping_id']
            return fix
        return {'kind': 'people'}

    # ------------------------------------------------------------ publish
    @api.model
    def publication_preview(self, version_id):
        """What changes, who is affected, and everything to confirm first."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('read')
        R.check_process(self.env, version.sudo().workflow_id.process_id)
        workflow = version.workflow_id
        published = workflow.published_version_id
        checks = self._engine().validate_for_publish(version.id)

        diff = self._diff(published.definition if published else None,
                          version.definition)
        affected = []
        for binding in self.env['biz.approval.binding'].sudo().search([
                ('workflow_id', '=', workflow.id), ('active', '=', True)]):
            affected.append({
                'label': binding.scope_label or workflow.company_id.name,
                'follows': binding.mode == 'follow',
                'note': {'follow': _('Follows this route'),
                         'pin': _('Stays on the version it was given'),
                         'paused': _('Paused')}.get(binding.mode, ''),
            })
        in_progress = self.env['biz.approval.request'].sudo().search_count([
            ('workflow_id', '=', workflow.id),
            ('state', 'in', ('pending', 'blocked')),
        ])
        return {
            'diff': diff,
            'affected': affected,
            'in_progress': in_progress,
            'errors': _route_words(self.env, checks['errors']),
            'warnings': checks['warnings'],
            'can_publish': self._can_publish(),
            'previous_revision': published.revision if published else 0,
            'revision': version.revision,
        }

    def _diff(self, before, after):
        """Two definitions, compared in whole sentences rather than in keys."""
        engine = self._engine()
        roles, names = engine._naming(after or {})
        groupings = {**engine._grouping_names(before or {}),
                     **engine._grouping_names(after or {})}
        old = {s['title']: s for s in D.decision_steps(before or {})}
        new = {s['title']: s for s in D.decision_steps(after or {})}
        rows = []
        old_sg = D.normalise(before or {})['safeguards']
        new_sg = D.normalise(after or {})['safeguards']
        if any(old_sg.get(k) != new_sg.get(k) for k in ('approval_rules', 'repeated')):
            rows.append({'kind': 'changed', 'title': _('Safeguards'),
                         'text': _('New requests will use %s.', _policy_label(after, ''))})
        for title, step in new.items():
            who = D.who_label(step.get('who'), roles, names, groupings)
            if title not in old:
                rows.append({
                    'kind': 'added', 'title': title,
                    'text': (_('Nobody checks this; it is applied at once '
                               'and recorded.') if step['kind'] == 'fast'
                             else _('Decided by %s.', who)),
                })
            elif old[title].get('min_amount') != step.get('min_amount'):
                amount = step.get('min_amount') or 0
                rows.append({
                    'kind': 'changed', 'title': title,
                    'text': (_('Now only from %s and above.',
                               '{:,.0f}'.format(float(amount))) if amount
                             else _('Now applies whatever the amount.')),
                })
            elif D.who_label(old[title].get('who'), roles, names,
                             groupings) != who:
                rows.append({'kind': 'changed', 'title': title,
                             'text': _('Now decided by %s.', who)})
        for title in old:
            if title not in new:
                rows.append({'kind': 'removed', 'title': title,
                             'text': _('This check no longer happens.')})
        return rows

    @api.model
    def publish(self, version_id, expected_draft_revision=None,
                effective_from=None, reason=None, confirmations=None):
        """Make this draft the one future requests follow."""
        self._require_config()
        found = self.env['biz.approval.workflow.version'].sudo().browse(
            int(version_id)).exists()
        R.check_process(self.env, found.workflow_id.process_id)
        self._refuse_managed(found.workflow_id)
        result = self._engine().publish(
            int(version_id), expected_draft_revision, effective_from,
            _clip(reason), confirmations or [])
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        result['publisher'] = self.env.user.name
        result['workflow_id'] = version.workflow_id.id
        result['name'] = version.workflow_id.name
        result['in_progress'] = self.env['biz.approval.request'].sudo(
        ).search_count([('workflow_id', '=', version.workflow_id.id),
                        ('state', 'in', ('pending', 'blocked'))])
        return result

    # ========================================================== the people
    @api.model
    def get_people(self, company_id=None, grouping_id=None):
        """Who fills each responsibility, where, with the gaps called out.

        GROUPINGS P2: while `pb_group.groupings` is off this is exactly the
        screen it always was (`grouping_id` is ignored and the payload carries
        no new key). While it is on, `_people_grouped` draws the columns of
        the chosen grouping instead.
        """
        self._require_config()
        company = self._company(company_id)
        if groupings_on(self.env):
            return self._people_grouped(company, grouping_id)
        roles = self.env['biz.approval.role'].sudo().search([])
        scopes = [{'key': '', 'label': company.name}]
        for level in self._approval_scope_options(
                self.env['biz.approval.process'], company):
            if level.get('level') != 'division':
                continue
            scopes += [{'key': o['key'], 'label': o['label']}
                       for o in level.get('options') or []]

        held = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)])
        by_seat = {}
        for row in held:
            by_seat['%s|%s' % (row.role_key, row.scope_key or '')] = row

        # WHICH EMPTY SEATS ACTUALLY STOP SOMETHING. Every responsibility in
        # the catalogue starts with nobody in it, and most of them are never
        # asked for: calling all nine a gap would be noise nobody could act on.
        # A gap is an empty seat a real route NEEDS — so the roles named by a
        # workflow in this company are looked up first, and only those count.
        needed = self._roles_in_use(company)

        rows, gaps = [], []
        platform = R.is_platform_person(self.env)
        for role in roles:
            if not platform and role.key in R.PLATFORM_HELD_ROLES:
                # UPDATES P6 — the platform's own seat is not a client's.
                continue
            cells = []
            for scope in scopes:
                seat = by_seat.get('%s|%s' % (role.key, scope['key']))
                cell = {'scope_key': scope['key'], 'label': scope['label']}
                if seat:
                    cell.update(self._seat_payload(seat, company))
                elif not scope['key']:
                    cell['state'] = 'empty'
                    cell['text'] = _('Nobody for the whole company yet')
                    # An empty company-wide seat stops a request exactly as
                    # hard as an empty divisional one; it is only worth saying
                    # so when a route asks for it.
                    if role.key in needed:
                        gaps.append({'role_key': role.key, 'role': role.name,
                                     'scope_key': '', 'scope': company.name})
                elif role.fallback_to_company:
                    company_seat = by_seat.get('%s|' % role.key)
                    # a group covers with all its people (APPROVALS P8)
                    covering = company_seat._members() if company_seat \
                        else self.env['res.users']
                    cell['state'] = 'inherited'
                    cell['text'] = (
                        _('Covered by %s', ', '.join(
                            self._person_shown(u)[0] for u in covering))
                        if covering else _('Nobody'))
                else:
                    cell['state'] = 'gap'
                    cell['text'] = _('Needs a person')
                    gaps.append({'role_key': role.key, 'role': role.name,
                                 'scope_key': scope['key'],
                                 'scope': scope['label']})
                cells.append(cell)
            rows.append({
                'key': role.key, 'name': role.name,
                'description': role.description or '',
                'rule': (_('the company-wide person covers a part of the '
                           'business that has nobody')
                         if role.fallback_to_company
                         else _('each part of the business needs its own '
                                'person')),
                'pool': bool(role.is_pool),
                'cells': cells,
            })

        return {
            'company_id': company.id,
            'company_name': company.name,
            'scopes': scopes,
            'roles': rows,
            'gaps': gaps,
            'delegations': self.list_delegations(company.id),
            'can_config': True,
        }

    def _roles_in_use(self, company):
        """Every responsibility a route in this company actually names.

        Read from the DEFINITION documents rather than from a stored link,
        because a step's "who" is part of the document and there is no other
        truth about it. Drafts count: somebody halfway through building a
        route wants to know about the seat it will need before they publish.
        """
        keys = set()
        versions = self.env['biz.approval.workflow.version'].sudo().search([
            ('company_id', '=', company.id),
            ('status', 'in', ('draft', 'published')),
        ], limit=MAX_ROWS)
        for version in versions:
            for step in D.decision_steps(version.definition):
                who = step.get('who') or {}
                if who.get('mode') == 'role' and who.get('role'):
                    keys.add(who['role'])
        return keys

    # ------------------------------------------------ GROUPINGS P2: by unit
    def _role_steps(self, company):
        """`(route name, who)` for every responsibility step of a draft or
        published route in this company — the one reader `_role_usage` and
        `_role_groupings_in_use` share (same versions `_roles_in_use` reads).
        """
        versions = self.env['biz.approval.workflow.version'].sudo().search([
            ('company_id', '=', company.id),
            ('status', 'in', ('draft', 'published')),
        ], limit=MAX_ROWS)
        for version in versions:
            name = version.workflow_id.name or ''
            for step in D.decision_steps(version.definition):
                who = step.get('who') or {}
                if who.get('mode') == 'role' and who.get('role'):
                    yield name, who

    @staticmethod
    def _step_grouping(who):
        """The grouping id a `scope == 'grouping'` step looks at, or 0.

        P3 writes ``who = {'mode': 'role', 'role': <key>, 'scope':
        'grouping', 'grouping': <pb.grouping id>}``; P2 only reads it."""
        if (who or {}).get('scope') != 'grouping':
            return 0
        try:
            return int(who.get('grouping') or 0)
        except (TypeError, ValueError):
            return 0

    def _role_groupings_in_use(self, company):
        """`{(role_key, grouping_id)}` a draft or published route asks for:
        "the <responsibility> for the person's <grouping>". Empty until P3
        lets a step say so — the shape is read now so P3 needs no change
        here."""
        pairs = set()
        for _name, who in self._role_steps(company):
            grouping_id = self._step_grouping(who)
            if grouping_id:
                pairs.add((who['role'], grouping_id))
        return pairs

    def _roles_in_use_by_division(self, company, builtin):
        """The roles a route looks up per division: every role step except
        one that asks by ANOTHER grouping ("the budget holder for the
        person's country of work" never stops on an empty division). With
        no grouping step anywhere — every route before P3 — this is exactly
        `_roles_in_use`."""
        keys = set()
        for _name, who in self._role_steps(company):
            grouping_id = self._step_grouping(who)
            if not grouping_id or (builtin and grouping_id == builtin.id):
                keys.add(who['role'])
        return keys

    def _role_usage(self, company):
        """`{role_key: [{name, scope, grouping_id}]}` — the routes naming each
        responsibility, and how wide they look for it (the small "Time off ·
        by country of work" chips on the grid)."""
        usage, seen = {}, set()
        for name, who in self._role_steps(company):
            grouping_id = self._step_grouping(who)
            scope = 'grouping' if grouping_id else (
                'company' if (who.get('scope') or 'company') == 'company'
                else 'area')
            mark = (who['role'], name, scope, grouping_id)
            if mark in seen:
                continue
            seen.add(mark)
            usage.setdefault(who['role'], []).append({
                'name': name, 'scope': scope, 'grouping_id': grouping_id})
        return usage

    def _live_groupings(self):
        """The groupings a reader may split the grid by: live ones, the
        built-in first (created on first need, as the Group screen does)."""
        Grouping = self.env['pb.grouping'].sudo()
        self._safe(Grouping._ensure_builtin, default=None)
        live = Grouping.search([('state', '=', 'live')])
        return live.sorted(lambda g: (g.kind != 'division', g.sequence, g.id))

    def _grouping_scopes(self, company, grouping):
        """The grid's columns for one grouping: the whole company, then each
        unit with its headcount.

        The built-in grouping keeps TODAY's columns exactly — the divisions
        `_approval_scope_options` offers this company, keys `division:<id>` —
        and only adds the headcount. A field grouping's columns are its active
        units (`scope_options()`; merged-away units are archived and never
        drawn, so a key on one is ignored everywhere on this screen)."""
        scopes = [{'key': '', 'label': company.name, 'people': 0}]
        if grouping.kind == 'division':
            heads = {o['key']: o['people'] for o in self._safe(
                grouping.scope_options, default=[]) or []}
            for level in self._approval_scope_options(
                    self.env['biz.approval.process'], company):
                if level.get('level') != 'division':
                    continue
                scopes += [{'key': o['key'], 'label': o['label'],
                            'people': heads.get(o['key'], 0)}
                           for o in level.get('options') or []]
            return scopes
        scopes += [{'key': o['key'], 'label': o['label'],
                    'people': o['people']}
                   for o in self._safe(grouping.scope_options,
                                       default=[]) or []]
        return scopes

    def _grouped_cells(self, company, role, scopes, by_seat, needed,
                       grouping, pairs, division_needed=None):
        """One role's cells and gaps for one grouping (flag on).

        Owner decision D4: an empty box is a gap only where a route in use
        would really stop.
          * whole company — exactly as today;
          * built-in unit — as today, except that a no-fallback role's empty
            division is a gap only when a route names that role (and does
            not ask for it by another grouping);
          * field unit — the whole-company person covers it for EVERY role
            (P3 makes the engine agree for grouping steps); with nobody
            there either, it is a gap only when a route asks for this role by
            this grouping and somebody works in the unit.
        """
        cells, gaps = [], []
        company_seat = by_seat.get('%s|' % role.key)
        for scope in scopes:
            seat = by_seat.get('%s|%s' % (role.key, scope['key']))
            cell = {'scope_key': scope['key'], 'label': scope['label']}
            gap = False
            if seat:
                cell.update(self._seat_payload(seat, company))
            elif not scope['key']:
                cell['state'] = 'empty'
                cell['text'] = _('Nobody for the whole company yet')
                gap = role.key in needed
            elif grouping.kind == 'division' and role.fallback_to_company:
                covering = company_seat._members() if company_seat \
                    else self.env['res.users']
                cell['state'] = 'inherited'
                cell['text'] = (
                    _('Covered by %s', ', '.join(
                        self._person_shown(u)[0] for u in covering))
                    if covering else _('Nobody'))
            elif grouping.kind == 'division':
                gap = role.key in (needed if division_needed is None
                                   else division_needed)
                cell['state'] = 'gap' if gap else 'empty'
                cell['text'] = _('Needs a person') if gap \
                    else _('Nobody · not used yet')
            else:
                covering = company_seat._members() if company_seat \
                    else self.env['res.users']
                if covering:
                    cell['state'] = 'inherited'
                    cell['text'] = _('Covered by %s', ', '.join(
                        self._person_shown(u)[0] for u in covering))
                else:
                    gap = bool((role.key, grouping.id) in pairs
                               and scope.get('people'))
                    cell['state'] = 'gap' if gap else 'empty'
                    cell['text'] = _('Needs a person') if gap \
                        else _('Nobody · not used yet')
            if gap:
                gaps.append({'role_key': role.key, 'role': role.name,
                             'scope_key': scope['key'],
                             'scope': scope['label']})
            cells.append(cell)
        return cells, gaps

    def _no_value_text(self, grouping, count):
        """The quiet line under the grid about people in no unit."""
        if not count:
            return ''
        if grouping.kind == 'division':
            if count == 1:
                return _('1 person is in no unit. The whole-company person '
                         'covers them.')
            return _('%s people are in no unit. The whole-company person '
                     'covers them.', count)
        field = (grouping._field_label() or '').lower()
        if count == 1:
            return _('1 person has no %s. The whole-company person covers '
                     'them.', field)
        return _('%(n)s people have no %(field)s. The whole-company person '
                 'covers them.', n=count, field=field)

    def _people_grouped(self, company, grouping_id=None):
        """People & backups with the feature on: the columns of ONE grouping.

        Adds to today's payload (never removes or renames a key):
        `groupings_on`, `groupings` ([{id, name, icon, main, field_label}],
        built-in first), `grouping_id` (the one shown), `can_add_grouping`,
        `no_value` and
        `no_value_text`, `other_gaps` ([{grouping_id, name, count}] — unit
        gaps in the groupings NOT shown), `scopes[].people`, and
        `roles[].used_by` ([{name, scope, grouping_id}]).
        """
        Grouping = self.env['pb.grouping'].sudo()
        live = self._live_groupings()
        wanted = int(grouping_id or 0)
        shown = live.filtered(lambda g: g.id == wanted)[:1] or live[:1]
        if shown.kind == 'field':
            # New values on employee records become units (D3) — the same
            # refresh the Group screen runs when it is opened.
            self._safe(shown.sync_units, default=None)

        roles = self.env['biz.approval.role'].sudo().search([])
        held = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)])
        by_seat = {}
        for row in held:
            by_seat['%s|%s' % (row.role_key, row.scope_key or '')] = row
        needed = self._roles_in_use(company)
        division_needed = self._roles_in_use_by_division(
            company, live.filtered(lambda g: g.kind == 'division')[:1])
        pairs = self._role_groupings_in_use(company)
        usage = self._role_usage(company)
        platform = R.is_platform_person(self.env)
        roles = roles.filtered(
            lambda r: platform or r.key not in R.PLATFORM_HELD_ROLES)

        scopes = self._grouping_scopes(company, shown)
        rows, gaps = [], []
        for role in roles:
            cells, role_gaps = self._grouped_cells(
                company, role, scopes, by_seat, needed, shown, pairs,
                division_needed)
            gaps += role_gaps
            rows.append({
                'key': role.key, 'name': role.name,
                'description': role.description or '',
                'rule': (_('the company-wide person covers a part of the '
                           'business that has nobody')
                         if role.fallback_to_company
                         else _('each part of the business needs its own '
                                'person')),
                'pool': bool(role.is_pool),
                'cells': cells,
                'used_by': usage.get(role.key, []),
            })

        # The banner also says where ELSE something would stop. Only unit
        # gaps count there: the whole-company column is the same in every
        # grouping and is already counted above.
        other_gaps = []
        for grouping in live - shown:
            other_scopes = self._grouping_scopes(company, grouping)
            count = 0
            for role in roles:
                _cells, role_gaps = self._grouped_cells(
                    company, role, other_scopes, by_seat, needed, grouping,
                    pairs, division_needed)
                count += sum(1 for gap in role_gaps if gap['scope_key'])
            if count:
                other_gaps.append({
                    'grouping_id': grouping.id,
                    'name': grouping._display_name_for_screen(),
                    'count': count})

        catalogue = {entry['field']: entry for entry in self._safe(
            Grouping._field_catalogue, default=[]) or []}
        no_value = self._safe(lambda: shown._headcounts().get('', 0),
                              default=0) or 0
        return {
            'company_id': company.id,
            'company_name': company.name,
            'scopes': scopes,
            'roles': rows,
            'gaps': gaps,
            'delegations': self.list_delegations(company.id),
            'can_config': True,
            'groupings_on': True,
            'groupings': [{
                'id': g.id,
                'name': g._display_name_for_screen(),
                'icon': ('layers' if g.kind == 'division'
                         else (catalogue.get(g.field_name) or {}).get('icon')
                         or 'tag'),
                'main': g.kind == 'division',
                'field_label': g._field_label() or g.name or '',
            } for g in live],
            'grouping_id': shown.id,
            # "New grouping" opens the set-up only a group administrator may
            # use; for anybody else the pill is not drawn.
            'can_add_grouping': bool(self._safe(
                self.env['pb.group.room']._can_write, default=False)),
            'no_value': no_value,
            'no_value_text': self._no_value_text(shown, no_value),
            'other_gaps': other_gaps,
        }

    def _check_unit_key(self, scope_key):
        """A `unit:<id>` key may be given a holder only while the feature is
        on, and only for an active unit of a live grouping."""
        if not groupings_on(self.env):
            raise UserError(_(
                "Groupings are not switched on for this database yet."))
        kind, _sep, ident = (scope_key or '').partition(':')
        unit = self.env['pb.grouping.unit']
        if kind == 'unit' and ident.isdigit():
            unit = unit.sudo().browse(int(ident)).exists()
        if not unit or not unit.active or not unit.grouping_id.active \
                or unit.grouping_id.state != 'live' \
                or unit.grouping_id.kind != 'field':
            raise UserError(_(
                "That unit is no longer here. Reload the page and pick "
                "another."))
        return unit

    def _people_here(self, company, scope_key):
        """User ids of the people of this company who work in a unit (or a
        built-in division), for the picker to list first. Reads values with
        one grouped query; never calls `scope_key_for` (it may write)."""
        kind, _sep, ident = (scope_key or '').partition(':')
        if kind not in ('unit', 'division') or not ident.isdigit():
            return []
        Employee = self.env['hr.employee'].sudo()
        base = [('active', '=', True), ('company_id', '=', company.id),
                ('user_id', '!=', False)]
        if kind == 'division':
            Division = self.env['pb.division'].sudo()
            division = Division.browse(int(ident)).exists()
            if not division:
                return []
            departments = [dep for (dep,) in Employee._read_group(
                base + [('department_id', '!=', False)],
                ['department_id'], [])]
            wanted = [dep.id for dep in departments
                      if Division.division_for(dep) == division]
            if not wanted:
                return []
            return Employee.search(
                base + [('department_id', 'in', wanted)]).user_id.ids
        unit = self.env['pb.grouping.unit'].sudo().browse(int(ident)).exists()
        grouping = unit.grouping_id if unit else None
        field = grouping._employee_field() if grouping else None
        if not unit or field is None:
            return []
        keys = set(unit.value_ids.mapped('key'))
        raws = [raw for (raw,) in Employee._read_group(
            base, [grouping.field_name], [])]
        wanted = [raw.id if isinstance(raw, models.BaseModel) else raw
                  for raw in raws
                  if raw and grouping._value_key(field, raw) in keys]
        if not wanted:
            return []
        return Employee.search(
            base + [(grouping.field_name, 'in', wanted)]).user_id.ids

    def _seat_payload(self, seat, company):
        cover = self._safe(
            lambda: self.env['biz.approval.delegation'].covering(
                seat.user_id, company), default=None)
        holder, holder_id = self._person_shown(seat.user_id)
        backup, backup_id = self._person_shown(seat.backup_user_id)
        cover_name = self._person_shown(cover)[0] if cover else ''
        return {
            'state': 'pool' if seat.role_id.is_pool else 'held',
            'id': seat.id,
            'user_id': holder_id,
            'name': holder,
            # APPROVALS P8 — a group's people ("Any one of …"), its holder
            # when the list is still empty; ids so Change starts with them
            # ticked (never the platform's support login, as everywhere here)
            'pool_names': [self._person_shown(u)[0]
                           for u in seat._members()]
            if seat.role_id.is_pool else [],
            'pool_ids': [self._person_shown(u)[1]
                         for u in seat._members()
                         if self._person_shown(u)[1]]
            if seat.role_id.is_pool else [],
            # a group of one: if that person sends in their own request,
            # nobody else can approve it (People & backups says so, quietly)
            'pool_single': bool(seat.role_id.is_pool
                                and len(seat._members()) == 1),
            'backup_id': backup_id,
            'backup': backup,
            'since': fields.Date.to_string(seat.date_from) or '',
            'cover': cover_name,
            'note': seat.note or '',
            # UPDATES P6 — a seat the platform's support login holds: the
            # screen says so, and asks for one of the company's own people.
            'support': bool(not holder_id and seat.user_id),
        }

    def _person_shown(self, user):
        """`(name, id)` of a person as a set-up screen may show them.

        UPDATES P6: the platform's support login is shown to a client's admin
        only as "Platform support" — never its account, id or picture, the
        way the Access screens hide it (`biz_access.visible_people`).
        """
        if not user:
            return '', 0
        if not R.is_platform_person(self.env) and R.is_recovery(self.env, user):
            return _('Platform support'), 0
        return user.name or '', user.id

    @api.model
    def set_responsibility(self, company_id, role_key, scope_key, user_id,
                           backup_user_id=None, date_from=None, note=None,
                           pool_user_ids=None):
        """Name the person who holds one responsibility, in one place."""
        return self._set_responsibility(company_id, role_key, scope_key, user_id,
                                        backup_user_id, date_from, note, pool_user_ids)

    @api.model
    def _set_responsibility(self, company_id, role_key, scope_key, user_id,
                            backup_user_id=None, date_from=None, note=None, pool_user_ids=None,
                            *, previous_members=()):
        """Only server-side Undo may supply the old seat's members. The system
        user can be inactive, so a historical placeholder is not a new pick.
        Keep the ordinary rights checks, audit event and waiting-seat updates.
        """
        self._require_config()
        company = self._company(company_id)
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', role_key)], limit=1)
        if not role:
            raise UserError(_("That responsibility is no longer in the list."))
        R.check_role(self.env, role)
        user = self.env['res.users'].sudo().browse(int(user_id or 0)).exists()

        def previous_support(member):
            return (member.id in previous_members and R.is_platform_person(self.env)
                    and (member.id == SUPERUSER_ID or (company in member.company_ids and R.is_recovery(self.env, member))))

        if not role.is_pool and (not user or not (user._can_hold_approval_seat(company) or previous_support(user))):
            raise UserError(_("That person cannot hold a responsibility."))
        if user and company.id not in user.company_ids.ids and not previous_support(user):
            raise UserError(_("%s does not work in this company.", user.name))
        pool_ids = [int(u) for u in (pool_user_ids or []) if u] \
            if role.is_pool else []
        if role.is_pool and not pool_ids and user:
            # a group named with one person only is a group of that person
            pool_ids = [user.id]
        if role.is_pool and not pool_ids:
            raise UserError(_("Choose at least one person."))
        R.check_people(self.env, [user.id if user else 0,
                                  int(backup_user_id or 0)] + pool_ids)
        if role.is_pool:
            # APPROVALS P8 — the same refusal a single holder meets, for EVERY
            # person in a group, whoever is setting it up: a self-service login
            # that cannot hold a seat in this company cannot be in the group.
            for member in self.env['res.users'].sudo().browse(
                    pool_ids).exists():
                if not member._can_hold_approval_seat(company) and not previous_support(member):
                    raise UserError(_(
                        "%s cannot hold a responsibility here: they need an "
                        "active staff login in this company.", member.name))
        if not R.is_platform_person(self.env):
            # UPDATES P6 — a client's admin names people of THIS company: a
            # backup or a group member from elsewhere could never decide.
            others = self.env['res.users'].sudo().browse(
                [int(backup_user_id or 0)] + pool_ids).exists()
            for other in others:
                if not other._can_hold_approval_seat(company):
                    raise UserError(_(
                        "%s cannot stand in here: they need an active staff "
                        "login in this company.", other.name))

        Responsibility = self.env['biz.approval.responsibility']
        scope_key = scope_key or ''
        if scope_key.startswith('unit:'):
            # GROUPINGS P2 — a unit of a live grouping, and nothing else.
            self._check_unit_key(scope_key)
        existing = Responsibility.sudo().search([
            ('company_id', '=', company.id), ('role_id', '=', role.id),
            ('scope_key', '=', scope_key), ('active', '=', True)], limit=1)
        label = self._scope_label(company, scope_key)
        values = {
            'user_id': user.id if user else False,
            'backup_user_id': int(backup_user_id) if backup_user_id else False,
            'scope_label': label,
            'note': _clip(note),
        }
        if date_from:
            values['date_from'] = fields.Date.to_date(date_from)
        if role.is_pool:
            # A group has no backup (P8). The screen sends none for it, and a
            # backup stored from before the group stays as it was — kept,
            # never used — rather than being wiped by a save.
            values.pop('backup_user_id')
            if user and user.id not in pool_ids:
                values['user_id'] = pool_ids[0]
            values['pool_user_ids'] = [(6, 0, pool_ids)]
        before = {
            'user_id': existing.user_id.id if existing else 0,
            'backup_user_id': existing.backup_user_id.id if existing else 0,
            'pool_user_ids': existing.pool_user_ids.ids if existing else [],
        }
        before_backup = existing.backup_user_id if existing else None
        Seat = self.env['biz.approval.request.seat'].sudo()
        open_before = Seat.search_count([
            ('company_id', '=', company.id), ('status', '=', 'open')]) \
            if existing and role.is_pool else 0
        if existing:
            # people ADDED to a group get the requests already waiting for it
            # (`biz.approval.responsibility.write` → `_seat_added_members`)
            existing.write(values)
            seat = existing
        else:
            seat = Responsibility.create(dict(
                values, company_id=company.id, role_id=role.id,
                scope_key=scope_key))
        if role.is_pool:
            named = ', '.join(seat.sudo()._members().mapped('name')) \
                or _('a group of people')
        else:
            named = user.name if user else _('a group of people')
        summary = _("%(who)s made %(name)s the %(role)s for %(where)s",
                    who=self.env.user.name, name=named,
                    role=role.name, where=label)
        # UPDATES P6 — the trail says what changed about the backup too: a
        # backup is who decides when the holder is away or proposed it.
        backup_now = seat.sudo().backup_user_id
        if backup_now != (before_backup or self.env['res.users']):
            summary = '%s · %s' % (summary, (
                _("backup: %s", backup_now.name) if backup_now
                else _("no backup")))
        self.env['biz.approval.event']._log(
            'responsibility_changed', summary,
            company=company,
            payload={'role_key': role.key, 'scope_key': scope_key,
                     'before': before,
                     'after': {'user_id': seat.user_id.id,
                               'backup_user_id': seat.backup_user_id.id,
                               'pool_user_ids': seat.pool_user_ids.ids}})
        added = (Seat.search_count([('company_id', '=', company.id),
                                    ('status', '=', 'open')]) - open_before) \
            if existing and role.is_pool else 0
        return {'id': seat.id, 'added_to_waiting': max(added, 0)}

    @api.model
    def clear_responsibility(self, company_id, role_key, scope_key):
        """Leave a seat empty again. Requests from there will say so."""
        self._require_config()
        company = self._company(company_id)
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', role_key)], limit=1)
        if not role:
            raise UserError(_("That responsibility is no longer in the list."))
        R.check_role(self.env, role)
        rows = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('role_id', '=', role.id),
            ('scope_key', '=', scope_key or ''), ('active', '=', True)])
        if rows:
            rows.write({'active': False})
            self.env['biz.approval.event']._log(
                'responsibility_changed',
                _("%(who)s left \"%(role)s\" for %(where)s with nobody in it",
                  who=self.env.user.name, role=role.name,
                  where=self._scope_label(company, scope_key)),
                company=company,
                payload={'role_key': role.key, 'scope_key': scope_key or ''})
        return {'cleared': len(rows)}

    def _scope_label(self, company, scope_key):
        if not scope_key:
            return company.name
        if scope_key.startswith('unit:'):
            # GROUPINGS P2 — a unit's own name (archived ones keep theirs).
            return self.env['pb.grouping'].unit_label(scope_key) or scope_key
        for level in self._approval_scope_options(
                self.env['biz.approval.process'], company):
            for option in level.get('options') or []:
                if option['key'] == scope_key:
                    return option['label']
        return scope_key

    @api.model
    def user_options(self, term=None, role_key=None, company_id=None,
                     process_key=None, scope_key=None):
        """People who could hold a responsibility, and whether they may act.

        "Needs permission" is a real answer, not a guess: it is whether that
        person can READ the thing they would be asked to decide. Naming them
        anyway is allowed — the picker says what will still be missing.

        GROUPINGS P2: with the feature on and a unit's `scope_key`, the
        people who work in that unit come first, each row marked `here`.
        With the feature off the answer is exactly what it always was.
        """
        self._require_config()
        company = self._company(company_id)
        domain = [('active', '=', True), ('company_ids', 'in', company.id),
                  '|', ('share', '=', False),
                  '&', ('approval_supervisor_blocked_company_ids', 'not in', [company.id]),
                  '|', ('approval_supervisor_company_ids', 'in', company.id),
                  ('employee_ids', 'any', self.env['res.users']._portal_supervisor_employee_domain(company))]
        term = (term or '').strip()
        if term:
            domain += ['|', ('name', 'ilike', term), ('login', 'ilike', term)]
        if not R.is_platform_person(self.env):
            # UPDATES P6 — the platform's support login is not one of
            # theirs (the Access screens hide it the same way).
            domain += [('login', 'not in', list(R.recovery_logins(self.env)))]
        here = []
        if scope_key and groupings_on(self.env):
            here = self._safe(lambda: self._people_here(company, scope_key),
                              default=[]) or []
        if here:
            Users = self.env['res.users'].sudo()
            users = Users.search(domain + [('id', 'in', here)],
                                 limit=MAX_PEOPLE, order='name')
            users |= Users.search(domain + [('id', 'not in', users.ids)],
                                  limit=max(MAX_PEOPLE - len(users), 0),
                                  order='name') \
                if len(users) < MAX_PEOPLE else Users
        else:
            users = self.env['res.users'].sudo().search(
                domain, limit=MAX_PEOPLE, order='name')
        model = None
        if process_key:
            process = self.env['biz.approval.process']._by_key(process_key)
            model = process.model_name if process else None
        rows = []
        for user in users:
            allowed = True
            if user.share:
                allowed = user._can_hold_approval_seat(company)
            elif model and model in self.env:
                allowed = bool(self._safe(
                    lambda m=model, u=user: self.env['ir.model.access']
                    .with_user(u).check(m, 'read', raise_exception=False),
                    default=True))
            rows.append({
                'id': user.id,
                'name': user.name,
                'title': user.job_title or user.login,
                'avatar': '/web/image/res.users/%s/avatar_128' % user.id,
                'internal': not user.share,
                'eligible': allowed,
                'needs_permission': '' if allowed else _(
                    "Can be named, but cannot open this kind of request yet. "
                    "Give them the access first."),
            })
            if here:
                rows[-1]['here'] = user.id in here
        return rows

    # ------------------------------------------------------- the hand-overs
    @api.model
    def list_delegations(self, company_id=None):
        self._require_config()
        company = self._company(company_id)
        rows = []
        for row in self.env['biz.approval.delegation'].sudo().search(
                [('company_id', '=', company.id)], limit=MAX_ROWS):
            principal, principal_id = self._person_shown(row.principal_user_id)
            delegate, delegate_id = self._person_shown(row.delegate_user_id)
            rows.append({
                'id': row.id,
                'principal': principal,
                'principal_id': principal_id,
                'delegate': delegate,
                'delegate_id': delegate_id,
                'roles': row.role_ids.mapped('name'),
                'date_from': fields.Date.to_string(row.date_from) or '',
                'date_to': fields.Date.to_string(row.date_to) or '',
                'reason': row.reason or '',
                'state': row.state,
                'live': row.state == 'active'
                and bool(row.date_from) and bool(row.date_to)
                and row.date_from <= fields.Date.context_today(self)
                <= row.date_to,
            })
        return rows

    @api.model
    def set_delegation(self, vals):
        """Arrange cover. Your own is yours; anybody else's is an admin's."""
        self._require_config()
        vals = vals or {}
        company = self._company(vals.get('company_id'))
        principal = int(vals.get('principal_user_id') or self.env.uid)
        if principal != self.env.uid and not self._is_admin():
            raise AccessError(_(
                "You can arrange cover for yourself. Arranging it for "
                "somebody else is for whoever looks after approvals."))
        delegate = int(vals.get('delegate_user_id') or 0)
        if not delegate:
            raise UserError(_("Say who is covering."))
        R.check_people(self.env, [principal, delegate])
        if not (vals.get('reason') or '').strip():
            raise UserError(_("Say why, so the trail makes sense later."))
        row = self.env['biz.approval.delegation'].create({
            'company_id': company.id,
            'principal_user_id': principal,
            'delegate_user_id': delegate,
            'role_ids': [(6, 0, [int(r) for r in (vals.get('role_ids') or [])
                                 if r])],
            'date_from': fields.Date.to_date(vals.get('date_from'))
            or fields.Date.context_today(self),
            'date_to': fields.Date.to_date(vals.get('date_to')),
            'reason': _clip(vals.get('reason')),
        })
        self.env['biz.approval.event']._log(
            'delegation_changed',
            _("%(a)s is covering for %(b)s",
              a=row.delegate_user_id.name, b=row.principal_user_id.name),
            company=company, payload={'delegation_id': row.id})
        return {'id': row.id}

    @api.model
    def end_delegation(self, delegation_id, note=None):
        self._require_config()
        row = self.env['biz.approval.delegation'].browse(
            int(delegation_id)).exists()
        if not row:
            raise UserError(_("That hand-over no longer exists."))
        if row.principal_user_id.id != self.env.uid and not self._is_admin():
            raise AccessError(_(
                "Only the person being covered, or whoever looks after "
                "approvals, can stop this."))
        row.action_revoke()
        return {'id': row.id, 'state': row.state}

    # ========================================================== the trail
    @api.model
    def get_history(self, company_id=None, kind=None, cursor=None):
        """What changed and who did it, in plain words."""
        self._require_config()
        company = self._company(company_id)
        domain = ['|', ('company_id', '=', False),
                  ('company_id', '=', company.id)]
        families = {
            'publishes': ['published', 'setting_changed'],
            'decisions': ['decided', 'submitted', 'returned', 'rejected',
                          'applied', 'cancelled'],
            'exceptions': ['exception_used', 'grant_changed'],
            'handovers': ['delegation_changed', 'responsibility_changed',
                          'reassigned'],
        }
        if kind and kind in families:
            domain.append(('kind', 'in', families[kind]))
        if cursor:
            domain.append(('id', '<', int(cursor)))
        events = self.env['biz.approval.event'].search(
            domain, limit=MAX_HISTORY, order='stamp desc, id desc')
        labels = dict(self.env['biz.approval.event']._fields['kind'].selection)
        rows = []
        for event in events:
            who, who_id = self._person_shown(event.user_id)
            rows.append({
                'id': event.id,
                'when': fields.Datetime.to_string(event.stamp) or '',
                'who': who,
                'avatar': ('/web/image/res.users/%s/avatar_128' % who_id)
                if who_id else '',
                'kind': event.kind,
                'kind_label': labels.get(event.kind, ''),
                'summary': event.summary or '',
            })
        return {'rows': rows,
                'cursor': rows[-1]['id'] if len(rows) == MAX_HISTORY else 0}

    # ============================================ many rows, one press
    @api.model
    def _bulk_processes(self, process_keys):
        keys = []
        for key in (process_keys or [])[:MAX_ROWS]:
            if isinstance(key, str) and key and key not in keys:
                keys.append(key)
        Process = self.env['biz.approval.process'].sudo()
        platform = R.is_platform_person(self.env)
        return [p for p in (Process._by_key(k) for k in keys) if p and (
            platform or p.key not in R.PLATFORM_HELD_PROCESSES)]

    @api.model
    def bulk_no_approval_preview(self, process_keys, company_id=None):
        """What switching approval off for these would touch, before it does.

        Requests already waiting keep the route they started on — a published
        version is never edited — so they are counted, not changed.
        """
        self._require_config()
        company = self._company(company_id)
        Binding = self.env['biz.approval.binding'].sudo()
        Request = self.env['biz.approval.request'].sudo()
        rows = []
        for process in self._bulk_processes(process_keys):
            exceptions = Binding.search_count([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id),
                ('scope_key', '!=', ''), ('active', '=', True),
                ('workflow_id.name', '!=', NO_APPROVAL_NAME)]
                + self.UNMANAGED)
            waiting = Request.search_count([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id),
                ('state', 'in', ('pending', 'blocked'))])
            rows.append({'process_key': process.key,
                         'exceptions': exceptions, 'waiting': waiting,
                         'money': bool(process.money)})
        return {
            'rows': rows,
            'exceptions': sum(r['exceptions'] for r in rows),
            'waiting': sum(r['waiting'] for r in rows),
            'can_publish': self._can_publish(),
        }

    @api.model
    def set_no_approval_bulk(self, process_keys, company_id=None,
                             include_exceptions=True, reason=None,
                             confirmations=None):
        """Put every named process on "No approval needed" in one press.

        Each process goes through the same seed call a single row uses, inside
        its own savepoint, so one that cannot be switched is reported and the
        rest still are. What each one was on before is returned as an undo
        note: the old company-wide route is ENDED, never deleted, so putting
        it back is re-activating what was there.
        """
        self._require_config()
        if not self._can_publish():
            raise AccessError(_(
                "Switching approval off is a publish. Ask whoever may publish "
                "approval routes."))
        company = self._company(company_id)
        processes = self._bulk_processes(process_keys)
        confirmed = set(confirmations or [])
        money = [p.name for p in processes if p.money and p.connected]
        if money and 'money_fast' not in confirmed:
            raise UserError(_(
                "Money leaves the company on %s. Confirm that nobody needs to "
                "check it first.", ', '.join(money)))

        why = _clip(reason) or _('Switched off together from the Matrix')
        Seed = self.env['biz.approval.seed']
        Binding = self.env['biz.approval.binding'].sudo()
        done, skipped, undo = [], [], []
        for process in processes:
            if not process.connected:
                skipped.append({'process_key': process.key, 'name': process.name,
                                'why': _('Not connected yet')})
                continue
            if Binding.search_count([('company_id', '=', company.id),
                                     ('process_id', '=', process.id),
                                     ('active', '=', True),
                                     ('workflow_id.managed_by', '!=', False)],
                                    limit=1):
                # LEAVESETUP P1: this company's routes for it are set on
                # another screen; switching only the Matrix's one off here
                # would change nothing anybody meets.
                skipped.append({'process_key': process.key, 'name': process.name,
                                'why': _("This route is set from Leave set-up.")})
                continue
            active = Binding.search([('company_id', '=', company.id),
                                     ('process_id', '=', process.id),
                                     ('active', '=', True)] + self.UNMANAGED)
            before_default = active.filtered(lambda b: not (b.scope_key or ''))
            narrower = active - before_default
            if len(before_default) == 1 \
                    and before_default.workflow_id.name == NO_APPROVAL_NAME \
                    and (not include_exceptions or all(
                        b.workflow_id.name == NO_APPROVAL_NAME
                        for b in narrower)):
                skipped.append({'process_key': process.key, 'name': process.name,
                                'why': _('Already needs no approval')})
                continue
            try:
                with self.env.cr.savepoint():
                    binding = Seed.set_no_approval_needed(
                        company, process.key, reason=why)
                    fast_wf = binding.workflow_id
                    repointed = []
                    if include_exceptions:
                        for other in narrower.filtered(
                                lambda b: b.workflow_id != fast_wf):
                            repointed.append([other.id, other.workflow_id.id])
                            other.write({'workflow_id': fast_wf.id})
            except (UserError, AccessError) as exc:
                skipped.append({'process_key': process.key, 'name': process.name,
                                'why': str(exc.args[0] if exc.args else exc)})
                continue
            undo.append({
                'process_key': process.key,
                'restore': (before_default - binding).ids,
                'fast_binding': binding.id,
                'fast_was_active': binding in before_default,
                'repointed': repointed,
            })
            done.append({'process_key': process.key, 'name': process.name})

        if done:
            self.env['biz.approval.event']._log(
                'binding_changed',
                _("%(who)s set %(n)s processes to \"No approval needed\": "
                  "%(names)s", who=self.env.user.name, n=len(done),
                  names=', '.join(d['name'] for d in done)),
                company=company,
                payload={'bulk': 'no_approval', 'reason': why,
                         'confirmations': sorted(confirmed), 'undo': undo})
        return {'done': done, 'skipped': skipped, 'undo': undo}

    @api.model
    def undo_no_approval_bulk(self, undo, company_id=None):
        """Put back what one bulk switch replaced, exactly."""
        self._require_config()
        if not self._can_publish():
            raise AccessError(_(
                "Putting the checks back is a publish. Ask whoever may "
                "publish approval routes."))
        company = self._company(company_id)
        Binding = self.env['biz.approval.binding'].sudo().with_context(
            active_test=False)
        Workflow = self.env['biz.approval.workflow'].sudo()

        def mine(ids, process):
            rows = Binding.browse([int(i) for i in ids or []]).exists()
            return rows.filtered(lambda b: b.company_id == company
                                 and b.process_id == process
                                 and not b.workflow_id.managed_by)

        restored = []
        for note in (undo or [])[:MAX_ROWS]:
            if not isinstance(note, dict):
                continue
            process = self.env['biz.approval.process'].sudo()._by_key(
                note.get('process_key') or '')
            if not process:
                continue
            R.check_process(self.env, process)
            fast = mine([note.get('fast_binding')], process)
            if fast and not note.get('fast_was_active'):
                fast.write({'active': False})
            mine(note.get('restore'), process).write({'active': True})
            for pair in note.get('repointed') or []:
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    continue
                other = mine([pair[0]], process)
                workflow = Workflow.browse(int(pair[1])).exists()
                if other and workflow and workflow.company_id == company \
                        and workflow.process_id == process \
                        and not workflow.managed_by:
                    other.write({'workflow_id': workflow.id})
            restored.append(process.name)

        if restored:
            self.env['biz.approval.event']._log(
                'binding_changed',
                _("%(who)s put the checks back on %(n)s processes: %(names)s",
                  who=self.env.user.name, n=len(restored),
                  names=', '.join(restored)),
                company=company, payload={'bulk': 'undo_no_approval'})
        return {'restored': len(restored)}

    # ================================================== where it applies
    @api.model
    def get_scheme_panel(self, process_key, scope_key=None, company_id=None):
        """Inherited / Shared / Custom for one place, and what will happen.

        The reusable panel's whole data contract. `scope_key` is the place
        being asked about; its exceptions are the bindings NARROWER than it,
        which is every binding whose key starts with this one plus a level.
        """
        self._require_config()
        company = self._company(company_id)
        process = self.env['biz.approval.process']._by_key(process_key)
        if not process:
            raise UserError(_("That kind of request is not in the list."))
        R.check_process(self.env, process)
        scope_key = scope_key or ''
        Binding = self.env['biz.approval.binding'].sudo()
        rows = Binding.search([('company_id', '=', company.id),
                               ('process_id', '=', process.id),
                               ('active', '=', True)] + self.UNMANAGED)
        here = rows.filtered(lambda b: (b.scope_key or '') == scope_key)[:1]
        default = rows.filtered(lambda b: not (b.scope_key or ''))[:1]
        exceptions = rows.filtered(
            lambda b: (b.scope_key or '').startswith(scope_key + '|')
            if scope_key else bool(b.scope_key))

        if not here:
            # nothing of its own: it follows whatever the company uses
            selection = 'inherit'
            using = default
        else:
            # its own binding. Whether that is "shared" or "custom" is not a
            # stored flag — it is simply whether anywhere ELSE points at the
            # same route, which is the only definition a reader can check.
            version = here.workflow_id.published_version_id
            definition = (version.definition or {}) if version else {}
            steps = definition.get('steps') or []
            is_fast = len(steps) == 1 and steps[0].get('kind') == 'fast'
            shared = Binding.search_count([
                ('workflow_id', '=', here.workflow_id.id),
                ('active', '=', True)])
            selection = 'none' if is_fast else (
                'shared' if shared > 1 else 'custom')
            using = here

        version = using.workflow_id.published_version_id if using else None
        return {
            'company_id': company.id,
            'process_key': process.key,
            'process_name': process.name,
            'scope_key': scope_key,
            'scope_label': self._scope_label(company, scope_key),
            'selection': selection,
            'workflow_id': using.workflow_id.id if using else 0,
            'workflow_name': using.workflow_id.name if using else '',
            'route_labels': (version.route_labels or []) if version else [],
            'summary': (version.summary or '') if version else '',
            'source': self._panel_source(company, selection, using, version),
            'revision': using.revision if using else 0,
            'exceptions': [{
                'scope_key': b.scope_key or '',
                'label': b.scope_label or b.scope_key,
                'workflow_id': b.workflow_id.id,
                'workflow_name': b.workflow_id.name,
                'route_labels': (b.workflow_id.published_version_id.route_labels
                                 or []) if b.workflow_id.published_version_id
                else [],
            } for b in exceptions],
            'choices': self._panel_choices(company, process),
            'can_config': self._can_config(),
        }

    def _panel_source(self, company, selection, binding, version):
        if selection == 'inherit':
            return _('%s — the route everywhere here', company.name) \
                if binding else _('No route has been chosen yet')
        if selection == 'shared':
            return _('Shared with other parts of the business')
        return _('Only this one — it is shown on the Matrix as an exception')

    def _panel_choices(self, company, process):
        """The routes this place could be pointed at instead."""
        rows = []
        for workflow in self.env['biz.approval.workflow'].sudo().search([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id), ('active', '=', True),
                ('managed_by', '=', False)], limit=MAX_ROWS):
            version = workflow.published_version_id
            rows.append({
                'workflow_id': workflow.id,
                'name': workflow.name,
                'published': bool(version),
                'route_labels': (version.route_labels or []) if version else [],
                'is_no_approval': workflow.name == NO_APPROVAL_NAME,
            })
        return rows

    @api.model
    def set_scheme_binding(self, process_key, scope_key, selection,
                           workflow_id=None, company_id=None,
                           expected_revision=None):
        """Point one place at a route — or back at whatever the company uses."""
        self._require_config()
        company = self._company(company_id)
        process = self.env['biz.approval.process']._by_key(process_key)
        if not process:
            raise UserError(_("That kind of request is not in the list."))
        R.check_process(self.env, process)
        self._refuse_leave_on_paths(company, process)
        scope_key = scope_key or ''
        if not scope_key:
            raise UserError(_(
                "The whole company's route is changed on the Matrix, not "
                "here."))
        Binding = self.env['biz.approval.binding']
        existing = Binding.sudo().search([
            ('company_id', '=', company.id),
            ('process_id', '=', process.id),
            ('scope_key', '=', scope_key), ('active', '=', True)]
            + self.UNMANAGED, limit=1)
        if existing and expected_revision is not None \
                and int(expected_revision) != existing.revision:
            raise UserError(_(
                "This changed while you were looking at it. Reload to see the "
                "latest."))

        if selection == 'inherit':
            if existing:
                existing.write({'active': False})
            self.env['biz.approval.event']._log(
                'binding_changed',
                _("%(who)s put %(where)s back on the route the rest of the "
                  "company uses", who=self.env.user.name,
                  where=self._scope_label(company, scope_key)),
                company=company, payload={'scope_key': scope_key})
            return self.get_scheme_panel(process_key, scope_key, company.id)

        if selection == 'none':
            workflow = self.env['biz.approval.seed'].ensure_no_approval_workflow(
                company, process_key,
                reason=_('No approval required for %(where)s',
                         where=self._scope_label(company, scope_key)))
        else:
            workflow = self.env['biz.approval.workflow'].browse(
                int(workflow_id or 0)).exists()
        if not workflow or workflow.company_id != company \
                or workflow.process_id != process:
            raise UserError(_("Choose a route for this to follow."))
        self._refuse_managed(workflow)
        label = self._scope_label(company, scope_key)
        if existing:
            existing.write({'workflow_id': workflow.id, 'scope_label': label})
        else:
            Binding.create({
                'company_id': company.id,
                'process_id': process.id,
                'scope_key': scope_key,
                'scope_label': label,
                'kind_key': 'any',
                'workflow_id': workflow.id,
                'mode': 'follow',
            })
        self.env['biz.approval.event']._log(
            'binding_changed',
            _("%(who)s put %(where)s on \"%(name)s\"",
              who=self.env.user.name, where=label, name=workflow.name),
            company=company, workflow=workflow,
            payload={'scope_key': scope_key})
        return self.get_scheme_panel(process_key, scope_key, company.id)
