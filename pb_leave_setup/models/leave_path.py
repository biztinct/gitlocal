# -*- coding: utf-8 -*-
"""LEAVESETUP P1 — leave approval paths (server foundation, no screen yet).

WHAT A PATH IS. "Who approves this kind of leave" as an ordered list of up to
four steps — their manager, their manager's manager, the department head, the
HR team, the payroll team, a named person with a stand-in. Every company has
four ready-made paths (Manager only / Manager, then HR / HR only / No
approval) and may add its own. A kind of leave has ONE main path per company
(`pb.leave.path.use` with no part of the business) and may have an exception
for one part of the business (`pb.division`, ruling LS6) on top of it (LS4).

HOW A PATH RUNS. On the existing approval engine, never beside it: each path
except "No approval" compiles to its own route (`biz.approval.workflow` with
`managed_by = 'leave_path'`), bound company-wide under `kind_key = 'lp:<id>'`.
The leave adapter (`leave_path_adapter.py`) sends that kind key for an ADOPTED
company; the engine prefers an exact kind over 'any', so an adopted company
follows its paths and every other company keeps the legacy "Time off" route.
Nothing in this phase adopts a company.

`leave_validation_type` IS A MIRROR (LS2): the kind's main path writes it, and
a write to it (the old drawer, the stock form, an import) moves the main path
to the matching ready-made one.

MODULE-PRIVATE MARKERS. Seeding may write ready-made paths and the mirror must
not mirror itself back. Both are told so by a context value that is a Python
`object()` defined here — nothing that arrives over RPC can equal it.
"""

import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import LazyTranslate

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.biz_approval_workflow.models.chain_shim import (
    role_step, route,
)
from odoo.addons.pb_timeoff.models.hr_leave_approval import (
    LEAVE_PROCESS_KEY, OFFICER_GROUP,
)

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

#: seeding / the compiler may write a ready-made path (never from RPC)
_LP_INTERNAL = object()
#: the mirror is writing: do not mirror back (never from RPC)
_LP_MIRROR = object()
#: a path is writing its own steps in one go: the path checks and follows
#: them once, at the end, not after each line (never from RPC)
_LP_BATCH = object()

MANAGED_BY = 'leave_path'
KIND_PREFIX = 'lp:'
#: LEAVEPICK: six (was four) — "just tell them" steps count too.
MAX_STEPS = 6

READY_KEYS = [
    ('manager', 'Manager only'),
    ('both', 'Manager, then HR'),
    ('hr', 'HR only'),
    ('none', 'No approval'),
]
#: The names a ready-made path is created with, in every installed language.
READY_NAMES = {
    'manager': _lt('Manager only'),
    'both': _lt('Manager, then HR'),
    'hr': _lt('HR only'),
    'none': _lt('No approval'),
}
READY_STEPS = {
    'manager': ['manager'],
    'both': ['manager', 'hr'],
    'hr': ['hr'],
    'none': [],
}
STEP_KINDS = [
    ('manager', 'Their manager'),
    ('manager2', "Their manager's manager"),
    ('head', 'Department head'),
    ('hr', 'The HR team'),
    ('payroll', 'The payroll team'),
    ('person', 'A named person'),
    # LEAVEPICK — what the Approvals step picker could already do
    ('role', "Somebody's responsibility"),
    ('people', 'Several named people'),
]
#: The words a compiled step is titled with (in the company's language).
STEP_TITLES = {
    'manager': _lt('Their manager'),
    'manager2': _lt("Their manager's manager"),
    'head': _lt('Department head'),
    'hr': _lt('The HR team'),
    'payroll': _lt('The payroll team'),
    'person': _lt('A named person'),
    'role': _lt("Somebody's responsibility"),
    'people': _lt('Several named people'),
}
#: The steps whose person depends on who is asking.
RELATIVE_KINDS = ('manager', 'manager2', 'head')
#: The responsibility behind each team step (People & backups' names).
TEAM_ROLES = {'hr': 'hr_lead', 'payroll': 'payroll_mgr'}
#: The steps that ask whoever holds a responsibility — the ones that may be
#: "for the person's <grouping>".
ROLE_KINDS = ('hr', 'payroll', 'role')


def _builtin_grouping(env):
    """The built-in "Departments" grouping (its units are `pb.division`)."""
    Grouping = env.get('pb.grouping')
    if Grouping is None:
        return None
    return Grouping.sudo().with_context(active_test=False).search(
        [('kind', '=', 'division')], limit=1)


def unit_vals(env, vals):
    """LEAVEPICK — a path (or a kind's use of one) is for ONE unit of ANY
    grouping: `unit_key` = `division:<id>` (the built-in grouping) or
    `unit:<id>` (a grouping split by a field), empty for the whole company.
    `grouping_id` is always derived from the key, never trusted from a
    caller, and `division_id` is kept in step for the built-in grouping so
    every reader that knew only divisions still reads the same rows."""
    vals = dict(vals)
    if 'unit_key' in vals:
        key = (vals.get('unit_key') or '').strip() or False
    elif 'division_id' in vals:
        key = 'division:%d' % int(vals['division_id']) \
            if vals.get('division_id') else False
    else:
        return vals
    vals['unit_key'] = key
    vals['division_id'] = False
    vals['grouping_id'] = False
    if key:
        kind, _sep, ident = key.partition(':')
        ident = int(ident) if ident.isdigit() else 0
        if kind == 'division' and ident:
            builtin = _builtin_grouping(env)
            vals['division_id'] = ident
            vals['grouping_id'] = builtin.id if builtin else False
        elif kind == 'unit' and ident:
            unit = env['pb.grouping.unit'].sudo().with_context(
                active_test=False).browse(ident).exists()
            vals['grouping_id'] = unit.grouping_id.id if unit else False
    return vals


def unit_name(env, key):
    """The display name of a unit key ('' when it is gone)."""
    if not key:
        return ''
    Grouping = env.get('pb.grouping')
    return Grouping.unit_label(key) if Grouping is not None else ''


def unit_live(env, key):
    """Is this unit still a unit people can be in?"""
    if not key:
        return True
    Grouping = env.get('pb.grouping')
    return bool(Grouping is not None and Grouping._route_key_live(key))
VALIDATION_TO_READY = {
    'hr': 'hr', 'manager': 'manager', 'both': 'both', 'no_validation': 'none',
}
READY_TO_VALIDATION = {
    'none': 'no_validation', 'manager': 'manager', 'both': 'both', 'hr': 'hr',
}


def _internal(env):
    return env.context.get('pb_lp_internal') is _LP_INTERNAL


def _mirroring(env):
    return env.context.get('pb_lp_mirror') is _LP_MIRROR


def _batched(env):
    return env.context.get('pb_lp_batch') is _LP_BATCH


def _quiet(records):
    """The same records, allowed to write ready-made paths and not mirrored."""
    return records.with_context(pb_lp_internal=_LP_INTERNAL,
                                pb_lp_mirror=_LP_MIRROR)


class PbLeavePath(models.Model):
    _name = 'pb.leave.path'
    _description = 'Leave approval path'
    _order = 'company_id, sequence, id'

    name = fields.Char(required=True, translate=True)
    company_id = fields.Many2one(
        'res.company', required=True, index=True, ondelete='cascade',
        default=lambda self: self.env.company)
    ready_key = fields.Selection(
        READY_KEYS, string='Ready-made path', index=True, readonly=True,
        help='Set on the four ready-made paths; empty on a path of your own.')
    division_id = fields.Many2one(
        'pb.division', string='Part of the business', index=True,
        ondelete='restrict',
        help='Only for a path of your own that applies to one part of the '
             'business.')
    # LEAVEPICK — one unit of ANY grouping (Settings › Group); the built-in
    # grouping's unit keeps `division_id` in step (`unit_vals`).
    grouping_id = fields.Many2one(
        'pb.grouping', string='Grouping', index=True, ondelete='restrict',
        readonly=True)
    unit_key = fields.Char(
        string='Unit', index=True,
        help='`division:<id>` or `unit:<id>`; empty = the whole company.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    step_ids = fields.One2many('pb.leave.path.step', 'path_id',
                               string='Steps')
    workflow_id = fields.Many2one(
        'biz.approval.workflow', string='Route', readonly=True, copy=False,
        ondelete='set null', index=True)
    use_ids = fields.One2many('pb.leave.path.use', 'path_id',
                              string='Kinds of leave using it')

    # =============================================================== checks
    @api.constrains('name', 'company_id', 'active')
    def _check_lp_name(self):
        """C4 — one name per company, whatever the capitals."""
        for path in self.filtered('active'):
            mine = (path.name or '').strip().lower()
            others = self.sudo().search([
                ('company_id', '=', path.company_id.id), ('id', '!=', path.id)])
            if any((o.name or '').strip().lower() == mine for o in others):
                raise ValidationError(_("Another path already has this name."))

    @api.constrains('company_id', 'ready_key')
    def _check_lp_ready_once(self):
        """C1 — exactly one of each ready-made path per company."""
        for path in self.filtered('ready_key'):
            if self.sudo().with_context(active_test=False).search_count([
                    ('company_id', '=', path.company_id.id),
                    ('ready_key', '=', path.ready_key)]) > 1:
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))

    @api.constrains('name', 'step_ids', 'ready_key', 'division_id',
                    'unit_key', 'active')
    def _check_lp_steps(self):
        for path in self:
            path._lp_check_steps()

    def _lp_check_steps(self):
        """C2, C3, C5, C6 (a unit only on own paths) — the shape of a path."""
        self.ensure_one()
        path = self
        steps = path.step_ids.sorted(lambda s: (s.sequence, s.id))
        if path.ready_key:
            if path.unit_key or path.division_id:
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
            if steps.mapped('kind') != READY_STEPS[path.ready_key] \
                    and not _internal(self.env):
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
            return True
        if path.unit_key and not path.grouping_id:
            raise ValidationError(_("Choose a part of the business."))
        # C2
        if not steps:
            raise ValidationError(_(
                "Add at least one step. For leave nobody approves, use the "
                "ready-made \"No approval\" path."))
        if len(steps) > MAX_STEPS:
            raise ValidationError(_("A path can have at most six steps."))
        if all(s.tell_only for s in steps):
            raise ValidationError(_(
                "At least one step must approve. For leave nobody approves, "
                "use the ready-made \"No approval\" path."))
        # C3 — nobody is asked twice (whether to approve or to be told)
        people = [s.user_id.id for s in steps if s.kind == 'person']
        if len(people) != len(set(people)):
            raise ValidationError(_("The same person cannot be asked twice."))
        whos = [s._lp_who_key() for s in steps if s.kind != 'person']
        if len(whos) != len(set(whos)):
            raise ValidationError(_("The same step cannot be asked twice."))
        # C5
        if path.active:
            mine = path._lp_signature()
            for other in self.sudo().search([
                    ('company_id', '=', path.company_id.id),
                    ('id', '!=', path.id)]):
                if ((other.unit_key or False) == (path.unit_key or False)
                        and other._lp_signature() == mine):
                    raise ValidationError(_(
                        "This asks the same people as \"%s\". Use that path "
                        "instead.", other.name))
        return True

    def _lp_signature(self):
        """The people a path asks, in order: each step's "who", and whether it
        asks or only tells. Two paths with the same one ask the same people."""
        self.ensure_one()
        return tuple(
            s._lp_who_key() + (bool(s.tell_only),)
            for s in self.step_ids.sorted(lambda s: (s.sequence, s.id)))

    def _lp_asks(self, role_key):
        """Does a step of this path ASK (not only tell) whoever holds this
        responsibility — at any scope? Then the extra HR / payroll check at
        the end would only ask the same people again."""
        self.ensure_one()
        return any(s._lp_role_key() == role_key
                   for s in self.step_ids if not s.tell_only)

    @api.constrains('unit_key', 'grouping_id')
    def _check_lp_unit(self):
        for path in self.filtered('unit_key'):
            if not path.grouping_id or not unit_live(self.env, path.unit_key):
                raise ValidationError(_(
                    "That part of the business is no longer in use. Choose "
                    "another."))

    # ============================================================ lifecycle
    @api.model_create_multi
    def create(self, vals_list):
        if not _internal(self.env):
            for vals in vals_list:
                if vals.get('ready_key'):
                    raise ValidationError(_(
                        "The ready-made paths cannot be changed or removed."))
        vals_list = [unit_vals(self.env, vals) for vals in vals_list]
        paths = super(PbLeavePath, self.with_context(
            pb_lp_batch=_LP_BATCH)).create(vals_list).with_env(self.env)
        paths._lp_sync()
        return paths

    def write(self, vals):
        internal = _internal(self.env)
        if not internal:
            if 'ready_key' in vals:
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
            ready = self.filtered('ready_key')
            if ready and (set(vals) & {'name', 'step_ids', 'division_id',
                                       'unit_key'}
                          or ('active' in vals and not vals['active'])):
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
        vals = unit_vals(self.env, vals)
        if 'unit_key' in vals or ('active' in vals and not vals['active']):
            for path in self:
                changes = ('unit_key' in vals and (vals['unit_key'] or False)
                           != (path.unit_key or False))
                if (changes or ('active' in vals and not vals['active'])) \
                        and path.use_ids:
                    raise ValidationError(_(
                        "Kinds are using this path. Move them off it first."))
        result = super(PbLeavePath, self.with_context(
            pb_lp_batch=_LP_BATCH)).write(vals)
        if 'active' in vals and not vals['active']:
            self._lp_unbind(archive_route=True)
        if set(vals) & {'name', 'step_ids', 'active'}:
            self._lp_sync()
        return result

    def unlink(self):
        if self.filtered('ready_key') and not _internal(self.env):
            raise ValidationError(_(
                "The ready-made paths cannot be changed or removed."))
        if self.filtered('use_ids'):
            raise ValidationError(_(
                "Kinds are using this path. Move them off it first."))
        self._lp_unbind(archive_route=True)
        return super().unlink()

    # ============================================================ compiler
    def _lp_words(self, kind):
        """The title of a `kind` step in the company's own language — the
        language the route's step titles are written in, so compiling twice
        gives the same route."""
        self.ensure_one()
        lang = self.company_id.partner_id.lang or 'en_US'
        return STEP_TITLES[kind]._translate(lang)

    def _lp_legacy_safeguards(self):
        """The safeguards of the company's own (unmanaged) published leave
        route, or the seed's defaults when it has none."""
        self.ensure_one()
        workflow = self.company_id._lp_legacy_workflow()
        version = workflow.published_version_id if workflow else None
        sg = D.normalise(version.definition)['safeguards'] if version else route(
            escalate_days=self.env['hr.leave']._approval_escalate_days(),
            escalate_role='hr_lead')['safeguards']
        choice = self.env['biz.approval.engine']._local_choice(self.company_id, 'leave_paths')
        if choice in ('strict', 'balanced', 'flexible'):
            sg.update(independent=choice != 'flexible', repeated='different',
                      approval_rules={'prepared': choice != 'strict', 'personal': choice == 'flexible',
                                      'reason': False, 'notify': 0, 'exceptions': []})
        return sg

    def _lp_definition(self):
        """The route this path runs (DESIGN §3): its steps, then the tail.

        Step keys are stable (`s<step id>`, `x_hr`, `x_pay`) so a request in
        flight and the next version name the same step the same way. "No
        approval" never compiles (None)."""
        self.ensure_one()
        if self.ready_key == 'none':
            return None
        W = self._lp_words
        steps = []
        for step in self.step_ids.sorted(lambda s: (s.sequence, s.id)):
            key = 's%d' % step.id
            # LEAVEPICK: "just tell them" — told, never asked, never counted
            # as a check (the engine's `notify`)
            ask = 'notify' if step.tell_only else 'approve'
            if step.kind == 'manager':
                steps.append({
                    'key': key, 'kind': ask, 'title': W('manager'),
                    'who': {'mode': 'manager'}, 'min_amount': 0,
                    'condition': {'fact': 'lp_has_manager', 'op': 'eq',
                                  'value': True}})
            elif step.kind == 'manager2':
                steps.append({
                    'key': key, 'kind': ask,
                    'title': W('manager2'),
                    'who': {'mode': 'skip'}, 'min_amount': 0,
                    'condition': {'fact': 'lp_has_manager2', 'op': 'eq',
                                  'value': True}})
            elif step.kind == 'head':
                label = W('head')
                steps.append({
                    'key': key, 'kind': ask, 'title': label,
                    'who': {'mode': 'adapter', 'slot': 'head',
                            'label': label},
                    'min_amount': 0,
                    'condition': {'fact': 'lp_has_head', 'op': 'eq',
                                  'value': True}})
            elif step.kind in ROLE_KINDS:
                compiled = role_step(step._lp_title(), step._lp_role_key(),
                                     key=key, kind=ask)
                if step.grouping_id:
                    # "the <responsibility> for the person's <grouping>":
                    # the unit's own holder, else the whole-company one
                    compiled['who'].update(scope='grouping',
                                           grouping=step.grouping_id.id)
                steps.append(compiled)
            elif step.kind == 'person':
                name = step.user_id.sudo().name or W('person')
                steps.append({
                    'key': key, 'kind': ask, 'title': name,
                    'who': {'mode': 'adapter', 'slot': 'person:%d' % step.id,
                            'label': name},
                    'min_amount': 0, 'condition': None})
            elif step.kind == 'people':
                title = step._lp_title()
                if step.all_must and not step.tell_only:
                    # everyone named must approve (the engine's joint step)
                    steps.append({
                        'key': key, 'kind': 'joint', 'title': title,
                        'who': {'mode': 'people', 'all': True,
                                'user_ids': step.user_ids.sudo().sorted('id').ids},
                        'min_amount': 0, 'condition': None})
                else:
                    # any one of them: the leave names them (`people:<id>`),
                    # so the one asking is left out and the others decide
                    steps.append({
                        'key': key, 'kind': ask, 'title': title,
                        'who': {'mode': 'adapter',
                                'slot': 'people:%d' % step.id,
                                'label': title},
                        'min_amount': 0, 'condition': None})
        if not self._lp_asks('hr_lead'):
            steps.append(role_step(
                W('hr'), 'hr_lead', key='x_hr',
                condition={'fact': 'lp_extra_hr', 'op': 'eq', 'value': True}))
        if not self._lp_asks('payroll_mgr'):
            steps.append(role_step(
                W('payroll'), 'payroll_mgr', key='x_pay',
                condition={'fact': 'lp_extra_payroll', 'op': 'eq',
                           'value': True}))
        return {
            'schema_version': D.SCHEMA_VERSION,
            'steps': steps,
            'tiers': {'enabled': False, 'fact': None},
            'safeguards': self._lp_legacy_safeguards(),
        }

    def _lp_route_name(self):
        self.ensure_one()
        lang = self.company_id.partner_id.lang or 'en_US'
        return 'Time off · %s' % (self.with_context(lang=lang).name or '')

    def _lp_publish(self):
        """Make each path's route say what the path says. Idempotent: an
        identical definition publishes nothing. A definition the engine
        refuses leaves nothing behind (the draft, and a route made by this
        call, are removed) and raises."""
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        if not process:
            raise UserError(_("Time off approvals are not set up yet."))
        Seed = self.env['biz.approval.seed']
        Workflow = self.env['biz.approval.workflow'].sudo().with_context(
            active_test=False)
        Version = self.env['biz.approval.workflow.version'].sudo()
        published = 0
        for path in self.sudo():
            if path.ready_key == 'none':
                continue
            company = path.company_id
            publisher = Seed.publisher_for(company)
            name = path._lp_route_name()
            workflow = path.workflow_id
            made = False
            if not workflow:
                workflow = Workflow.create({
                    'name': name,
                    'company_id': company.id,
                    'process_id': process.id,
                    'owner_user_id': publisher.id,
                    'managed_by': MANAGED_BY,
                })
                made = True
                _quiet(path).write({'workflow_id': workflow.id})
            else:
                changes = {}
                if not workflow.active:
                    changes['active'] = True
                if workflow.name != name:
                    changes['name'] = name
                if changes:
                    workflow.write(changes)
            definition = path._lp_definition()
            current = workflow.published_version_id
            if current and D.canonical(current.definition) \
                    == D.canonical(definition):
                continue
            workflow.version_ids.filtered(
                lambda v: v.status == 'draft').unlink()
            draft = Version.create({
                'workflow_id': workflow.id,
                'revision': max(workflow.version_ids.mapped('revision')
                                or [0]) + 1,
                'status': 'draft',
                'definition': definition,
            })
            # as the company's own administrator, with the rules lifted and
            # the honest name kept (AM26); coverage is a publisher's question
            engine = self.env['biz.approval.engine'].with_user(
                publisher).sudo().with_context(approval_skip_coverage=True)
            checks = engine.validate_for_publish(draft.id)
            if checks['errors']:
                draft.unlink()
                if made:
                    _quiet(path).write({'workflow_id': False})
                    workflow.unlink()
                raise UserError(_(
                    "The approval path \"%(name)s\" could not be set up: "
                    "%(why)s", name=path.name,
                    why='; '.join(e['message'] for e in checks['errors'])))
            engine.publish(
                draft.id, draft.draft_revision, None,
                'Set from Leave set-up',
                [w['code'] for w in checks['warnings']])
            published += 1
        return published

    def _lp_bind(self):
        """One company-wide binding per path, `kind_key = 'lp:<id>'`."""
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        Binding = self.env['biz.approval.binding'].sudo().with_context(
            active_test=False)
        for path in self.sudo():
            if path.ready_key == 'none' or not path.workflow_id:
                continue
            kind = '%s%d' % (KIND_PREFIX, path.id)
            rows = Binding.search([
                ('company_id', '=', path.company_id.id),
                ('process_id', '=', process.id),
                ('scope_key', '=', ''), ('kind_key', '=', kind)],
                order='active desc, id desc')
            keep = rows[:1]
            if keep:
                changes = {}
                if not keep.active:
                    changes['active'] = True
                if keep.workflow_id != path.workflow_id:
                    changes['workflow_id'] = path.workflow_id.id
                if keep.mode != 'follow':
                    changes['mode'] = 'follow'
                if changes:
                    keep.write(changes)
            else:
                Binding.create({
                    'company_id': path.company_id.id,
                    'process_id': process.id,
                    'scope_key': '',
                    'scope_label': path.company_id.name,
                    'kind_key': kind,
                    'workflow_id': path.workflow_id.id,
                    'mode': 'follow',
                    'note': 'Set from Leave set-up',
                })
            (rows - keep).filtered('active').write({'active': False})
        return True

    def _lp_unbind(self, archive_route=False):
        """End the path's binding (kept as history) and, when asked, put its
        route away too."""
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        if not process:
            return False
        Binding = self.env['biz.approval.binding'].sudo()
        for path in self.sudo():
            Binding.search([
                ('company_id', '=', path.company_id.id),
                ('process_id', '=', process.id),
                ('kind_key', '=', '%s%d' % (KIND_PREFIX, path.id)),
                ('active', '=', True)]).write({'active': False})
            if archive_route and path.workflow_id.active:
                path.workflow_id.sudo().write({'active': False})
        return True

    def _lp_sync(self):
        """A path of an ADOPTED company follows its own changes at once:
        route published, binding in place. Nothing for anybody else."""
        for path in self.sudo():
            if (path.active and path.ready_key != 'none'
                    and path.company_id.pb_lp_adopted):
                path._lp_publish()
                path._lp_bind()
        return True

    # ========================================================= the ready four
    @api.model
    def _lp_ensure_ready(self, company):
        """The four ready-made paths of one company, made once, named in
        every installed language. Returns `{ready_key: path}`."""
        Path = _quiet(self.sudo().with_context(active_test=False))
        found = {p.ready_key: p for p in Path.search([
            ('company_id', '=', company.id), ('ready_key', '!=', False)])}
        langs = [code for code, _n in self.env['res.lang'].get_installed()]
        for sequence, (key, _label) in enumerate(READY_KEYS, start=1):
            if key in found:
                continue
            path = Path.with_context(lang='en_US').create({
                'name': READY_NAMES[key]._translate('en_US'),
                'company_id': company.id,
                'ready_key': key,
                'sequence': sequence,
                'step_ids': [(0, 0, {'kind': kind, 'sequence': index})
                             for index, kind in enumerate(READY_STEPS[key])],
            })
            others = {lang: READY_NAMES[key]._translate(lang)
                      for lang in langs if lang != 'en_US'}
            if others:
                path.update_field_translations('name', others)
            found[key] = path
        return found


class PbLeavePathStep(models.Model):
    _name = 'pb.leave.path.step'
    _description = 'Leave approval path step'
    _order = 'path_id, sequence, id'

    path_id = fields.Many2one('pb.leave.path', required=True, index=True,
                              ondelete='cascade')
    company_id = fields.Many2one(related='path_id.company_id', store=True,
                                 index=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection(STEP_KINDS, required=True, string='Who')
    user_id = fields.Many2one('res.users', string='Person',
                              ondelete='restrict')
    standin_user_id = fields.Many2one('res.users', string='Stand-in',
                                      ondelete='restrict')
    # LEAVEPICK — the Approvals step picker's choices, on a leave path
    role_id = fields.Many2one(
        'biz.approval.role', string='Responsibility', ondelete='restrict',
        help='For "Somebody\'s responsibility": which one.')
    grouping_id = fields.Many2one(
        'pb.grouping', string='For the person\'s', ondelete='restrict',
        help='For a responsibility or a team: the holder for the person\'s '
             'unit of this grouping. Empty = the whole company.')
    user_ids = fields.Many2many(
        'res.users', 'pb_leave_path_step_user_rel', 'step_id', 'user_id',
        string='People', help='For "Several named people".')
    all_must = fields.Boolean(
        string='Everyone must approve',
        help='For "Several named people": everyone approves, instead of any '
             'one of them.')
    tell_only = fields.Boolean(
        string='Only tell them',
        help='They are told about the request and are not asked to approve.')

    # ------------------------------------------------------------- words
    def _lp_role_key(self):
        """The responsibility this step asks ('' for any other step)."""
        self.ensure_one()
        if self.kind in TEAM_ROLES:
            return TEAM_ROLES[self.kind]
        if self.kind == 'role':
            return self.role_id.sudo().key or ''
        return ''

    def _lp_who_key(self):
        """Who this step reaches, as a comparable value (C3, C5)."""
        self.ensure_one()
        return (self.kind,
                self.user_id.id if self.kind == 'person' else 0,
                self._lp_role_key() if self.kind == 'role' else '',
                self.grouping_id.id if self.kind in ROLE_KINDS else 0,
                tuple(sorted(self.user_ids.ids)) if self.kind == 'people'
                else (),
                bool(self.all_must) if self.kind == 'people' else False)

    def _lp_title(self, lang=None):
        """The step's words, in the company's language unless `lang` says:
        "The HR team", "The HR team for the person's country of work",
        "Finance approver", "Any one of Ana, Bo", "Ana, Bo (everyone)"."""
        self.ensure_one()
        lang = lang or self.path_id.company_id.partner_id.lang or 'en_US'
        step = self.sudo().with_context(lang=lang)
        if step.kind in ('hr', 'payroll'):
            base = STEP_TITLES[step.kind]._translate(lang)
        elif step.kind == 'role':
            base = step.role_id.name or STEP_TITLES['role']._translate(lang)
        elif step.kind == 'people':
            names = ', '.join(step.user_ids.sorted('name').mapped('name'))
            if step.all_must and not step.tell_only:
                return _lt('%s (everyone)')._translate(lang) % names
            return _lt('Any one of %s')._translate(lang) % names
        else:
            return STEP_TITLES[step.kind]._translate(lang)
        if step.grouping_id:
            phrase = step.grouping_id._route_phrase() or ''
            return _lt("%(who)s for the person's %(grouping)s")._translate(
                lang) % {'who': base, 'grouping': phrase}
        return base

    @api.constrains('kind', 'role_id', 'grouping_id', 'user_ids', 'all_must',
                    'path_id')
    def _check_lp_pick(self):
        """C10 — a responsibility step names one; a grouping is in use; a
        step for several people names at least two who can sign in."""
        for step in self:
            if step.kind == 'role':
                if not step.role_id:
                    raise ValidationError(_("Choose the responsibility."))
                if step.role_id.key in TEAM_ROLES.values():
                    raise ValidationError(_(
                        "Use \"The HR team\" or \"The payroll team\" for "
                        "this one."))
            elif step.role_id:
                raise ValidationError(_("Choose who is asked at each step."))
            if step.grouping_id:
                if step.kind not in ROLE_KINDS:
                    raise ValidationError(_(
                        "Only a responsibility or a team can be for the "
                        "person's part of the business."))
                grouping = step.grouping_id.sudo()
                if not grouping.active or grouping.state != 'live':
                    raise ValidationError(_(
                        "That grouping is no longer in use. Choose another."))
            if step.kind == 'people':
                if len(step.user_ids) < 2:
                    raise ValidationError(_(
                        "Choose at least two people. For one person, use "
                        "\"A named person\"."))
                company = step.path_id.company_id
                for user in step.user_ids:
                    if not user.active or user.share \
                            or company not in user.company_ids:
                        raise ValidationError(_(
                            "Choose people who work in this company and can "
                            "sign in."))
            elif step.user_ids:
                raise ValidationError(_("Choose who is asked at each step."))

    @api.constrains('kind', 'user_id', 'standin_user_id', 'path_id')
    def _check_lp_person(self):
        """C7 — a named person always comes with a stand-in."""
        for step in self.filtered(lambda s: s.kind == 'person'):
            if not step.user_id or not step.standin_user_id:
                raise ValidationError(_("Choose the person and a stand-in."))
            if step.user_id == step.standin_user_id:
                raise ValidationError(_("The stand-in must be someone else."))
            company = step.path_id.company_id
            for user in step.user_id | step.standin_user_id:
                if not user.active or user.share \
                        or company not in user.company_ids:
                    raise ValidationError(_(
                        "Choose people who work in this company and can "
                        "sign in."))
            others = step.path_id.step_ids.filtered(
                lambda s: s != step and s.kind == 'person')
            if step.standin_user_id in others.user_id:
                raise ValidationError(_("The stand-in must be someone else."))

    def _lp_guard(self, paths):
        if not _internal(self.env) and paths.filtered('ready_key'):
            raise ValidationError(_(
                "The ready-made paths cannot be changed or removed."))

    @api.model_create_multi
    def create(self, vals_list):
        paths = self.env['pb.leave.path'].browse(
            [v.get('path_id') for v in vals_list if v.get('path_id')])
        self._lp_guard(paths.exists())
        steps = super().create(vals_list)
        if not _batched(self.env):
            steps.path_id._check_lp_steps()
            steps.path_id._lp_sync()
        return steps

    def write(self, vals):
        paths = self.path_id
        if vals.get('path_id'):
            paths |= self.env['pb.leave.path'].browse(vals['path_id'])
        self._lp_guard(paths)
        result = super().write(vals)
        if not _batched(self.env):
            paths = paths.exists()
            for path in paths:
                path._lp_check_steps()
            paths._lp_sync()
        return result

    def unlink(self):
        paths = self.path_id
        self._lp_guard(paths)
        result = super().unlink()
        if not _batched(self.env):
            paths = paths.exists()
            for path in paths:
                path._lp_check_steps()
            paths._lp_sync()
        return result


class PbLeavePathUse(models.Model):
    """Which path a kind of leave follows in one company: the MAIN row (no
    part of the business) and any exception rows on top of it (LS4)."""
    _name = 'pb.leave.path.use'
    _description = 'Leave approval path of a kind of leave'
    _order = 'company_id, leave_type_id, unit_key, id'

    company_id = fields.Many2one('res.company', required=True, index=True,
                                 ondelete='cascade')
    leave_type_id = fields.Many2one('hr.leave.type', required=True,
                                    index=True, ondelete='cascade',
                                    string='Kind of leave')
    division_id = fields.Many2one('pb.division', index=True,
                                  ondelete='cascade',
                                  string='Part of the business')
    # LEAVEPICK — the unit of any grouping (see `unit_vals`)
    grouping_id = fields.Many2one('pb.grouping', string='Grouping',
                                  index=True, ondelete='restrict',
                                  readonly=True)
    unit_key = fields.Char(string='Unit', index=True)
    path_id = fields.Many2one('pb.leave.path', required=True, index=True,
                              ondelete='restrict', string='Path')

    # NULLs are distinct in SQL, so the main row needs its own index
    _main_once = models.UniqueIndex(
        '(company_id, leave_type_id) WHERE unit_key IS NULL',
        'This kind of leave already has a path here.')
    _exception_once = models.UniqueIndex(
        '(company_id, leave_type_id, unit_key) '
        'WHERE unit_key IS NOT NULL',
        'This kind of leave already has a path here.')

    @api.constrains('company_id', 'leave_type_id', 'division_id', 'unit_key',
                    'path_id')
    def _check_lp_use(self):
        for use in self:
            # uniqueness, in words (the indexes are the backstop)
            if self.sudo().search_count([
                    ('id', '!=', use.id),
                    ('company_id', '=', use.company_id.id),
                    ('leave_type_id', '=', use.leave_type_id.id),
                    ('unit_key', '=', use.unit_key or False)]):
                raise ValidationError(_(
                    "This kind of leave already has a path here."))
            # LEAVEPICK: one kind follows ONE grouping for its exceptions, so
            # a person in two units never has two answers
            if use.unit_key and self.sudo().search_count([
                    ('company_id', '=', use.company_id.id),
                    ('leave_type_id', '=', use.leave_type_id.id),
                    ('unit_key', '!=', False),
                    ('grouping_id', '!=', use.grouping_id.id)]):
                raise ValidationError(_(
                    "This kind of leave already has paths for another "
                    "grouping. One kind follows one grouping at a time."))
            # C8
            if use.path_id.company_id != use.company_id:
                raise ValidationError(_(
                    "This path belongs to another company."))
            if use.leave_type_id.company_id \
                    and use.leave_type_id.company_id != use.company_id:
                raise ValidationError(_(
                    "This kind of leave belongs to another company."))
            if not use.path_id.active:
                raise ValidationError(_("That path is no longer in use."))
            # C9
            if not use.unit_key:
                if use.path_id.unit_key:
                    raise ValidationError(_(
                        "A path for one part of the business cannot be a "
                        "kind's main path."))
            else:
                if (use.path_id.unit_key or False) != use.unit_key:
                    raise ValidationError(_(
                        "Choose a path made for this part of the business."))
                if not use._lp_main():
                    raise ValidationError(_(
                        "Choose the kind's main path first."))

    def _lp_main(self):
        self.ensure_one()
        return self.sudo().search([
            ('company_id', '=', self.company_id.id),
            ('leave_type_id', '=', self.leave_type_id.id),
            ('unit_key', '=', False)], limit=1)

    @api.model
    def effective_path(self, leave_type, company, employee=None,
                       on_date=None):
        """The path a request follows: the exception for the unit the person
        is in (of the one grouping the kind's exceptions use), else the
        kind's main path, else nothing."""
        Use = self.sudo()
        base = [('company_id', '=', company.id),
                ('leave_type_id', '=', leave_type.id)]
        if employee:
            rows = Use.search(base + [('unit_key', '!=', False)])
            for grouping in rows.grouping_id.sorted(lambda g: (g.sequence,
                                                               g.id)):
                if not grouping.active or grouping.state != 'live':
                    continue
                key = grouping.scope_key_for(employee, on_date)
                if not key:
                    continue
                row = rows.filtered(lambda u, k=key: u.unit_key == k)[:1]
                if row:
                    return row.path_id
        row = Use.search(base + [('unit_key', '=', False)], limit=1)
        return row.path_id if row else self.env['pb.leave.path']

    # --------------------------------------------------------------- mirror
    def _lp_check_once(self, company_id, leave_type_id, unit_key,
                       exclude=()):
        """One row per (company, kind, unit), said in words BEFORE the
        database's unique index would refuse it."""
        if self.sudo().search_count([
                ('id', 'not in', list(exclude)),
                ('company_id', '=', company_id),
                ('leave_type_id', '=', leave_type_id),
                ('unit_key', '=', unit_key or False)], limit=1):
            raise ValidationError(_(
                "This kind of leave already has a path here."))

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [unit_vals(self.env, vals) for vals in vals_list]
        seen = set()
        for vals in vals_list:
            mark = (vals.get('company_id'), vals.get('leave_type_id'),
                    vals.get('unit_key') or False)
            if mark in seen:
                raise ValidationError(_(
                    "This kind of leave already has a path here."))
            seen.add(mark)
            self._lp_check_once(*mark)
        uses = super().create(vals_list)
        uses._lp_mirror_out({})
        return uses

    def write(self, vals):
        vals = unit_vals(self.env, vals)
        if set(vals) & {'company_id', 'leave_type_id', 'unit_key'}:
            for use in self:
                self._lp_check_once(
                    vals.get('company_id', use.company_id.id),
                    vals.get('leave_type_id', use.leave_type_id.id),
                    vals.get('unit_key', use.unit_key),
                    exclude=self.ids)
        before = {use.id: use.path_id for use in self}
        result = super().write(vals)
        if 'path_id' in vals or 'unit_key' in vals:
            self._lp_mirror_out(before)
        return result

    def unlink(self):
        for use in self.filtered(lambda u: not u.unit_key):
            if self.sudo().search_count([
                    ('company_id', '=', use.company_id.id),
                    ('leave_type_id', '=', use.leave_type_id.id),
                    ('unit_key', '!=', False), ('id', 'not in', self.ids)]):
                raise ValidationError(_(
                    "Choose the kind's main path first."))
        return super().unlink()

    def _lp_mirror_out(self, before):
        """The main row tells the kind what to say (`leave_validation_type`):
        No approval → nobody, a ready-made path → the same, a path of your
        own → the HR team. "No approval" is type-wide (LS5): for a kind
        several companies share, it is set or lifted for all of them."""
        if _mirroring(self.env):
            return
        Use = _quiet(self.sudo())
        Path = self.env['pb.leave.path']
        for use in Use.browse(self.ids).filtered(lambda u: not u.unit_key):
            path = use.path_id
            kind = use.leave_type_id
            value = READY_TO_VALIDATION.get(path.ready_key or '', 'hr')
            if kind.leave_validation_type != value:
                _quiet(kind.sudo()).write({'leave_validation_type': value})
            if kind.company_id:
                continue
            old = before.get(use.id)
            others = Use.search([('leave_type_id', '=', kind.id),
                                 ('unit_key', '=', False),
                                 ('id', '!=', use.id)])
            for other in others:
                ready = Path._lp_ensure_ready(other.company_id)
                if path.ready_key == 'none' \
                        and other.path_id.ready_key != 'none':
                    other.write({'path_id': ready['none'].id})
                elif old and old.ready_key == 'none' \
                        and path.ready_key != 'none' \
                        and other.path_id.ready_key == 'none':
                    other.write({'path_id': ready['hr'].id})


class ResCompanyLeavePaths(models.Model):
    _inherit = 'res.company'

    pb_lp_adopted = fields.Boolean(
        string='Leave approval paths in use', default=False, copy=False,
        help='Set when this company\'s leave follows its approval paths.')
    pb_lp_long_on = fields.Boolean(
        string='Ask HR about long leave', default=False)
    pb_lp_long_days = fields.Integer(
        string='Long leave is more than this many days', default=10)
    pb_lp_unpaid_on = fields.Boolean(
        string='Ask HR about unpaid leave', default=False)
    pb_lp_payrun_on = fields.Boolean(
        string='Ask payroll when that month is being paid', default=False)

    @api.constrains('pb_lp_long_days')
    def _check_pb_lp_long_days(self):
        for company in self:
            if company.pb_lp_long_days < 1:
                raise ValidationError(_(
                    "The number of days must be at least 1."))

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        companies._lp_ensure_company()
        return companies

    # -------------------------------------------------------------- seeding
    def _lp_ensure_company(self):
        """Idempotent: the four ready-made paths and one main row per kind of
        leave the company can see, taken from what the kind says today. Makes
        no route and no binding."""
        Path = self.env['pb.leave.path']
        Use = _quiet(self.env['pb.leave.path.use'].sudo())
        Kind = self.env['hr.leave.type'].sudo().with_context(active_test=False)
        for company in self.sudo():
            ready = Path._lp_ensure_ready(company)
            kinds = Kind.search(['|', ('company_id', '=', False),
                                 ('company_id', '=', company.id)])
            done = set(Use.search([('company_id', '=', company.id),
                                   ('unit_key', '=', False)])
                       .leave_type_id.ids)
            missing = kinds.filtered(lambda k: k.id not in done)
            if missing:
                Use.create([{
                    'company_id': company.id,
                    'leave_type_id': kind.id,
                    'path_id': ready[VALIDATION_TO_READY.get(
                        kind.leave_validation_type or 'hr', 'hr')].id,
                } for kind in missing])
        return True

    # ------------------------------------------------------------- adoption
    def _lp_legacy_workflow(self):
        """The company's own leave route: the workflow of its active,
        company-wide, unmanaged leave binding (empty recordset if none)."""
        self.ensure_one()
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        if not process:
            return self.env['biz.approval.workflow']
        binding = self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', self.id), ('process_id', '=', process.id),
            ('scope_key', '=', ''), ('active', '=', True),
            ('kind_key', '=', 'any'),
            ('workflow_id.managed_by', '=', False)], limit=1)
        return binding.workflow_id

    def _lp_engine_managed(self):
        """Is leave of this company on the approval engine at all (an active
        unmanaged leave binding)?"""
        self.ensure_one()
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        if not process:
            return False
        return bool(self.env['biz.approval.binding'].sudo().search_count([
            ('company_id', '=', self.id), ('process_id', '=', process.id),
            ('active', '=', True), ('workflow_id.managed_by', '=', False)],
            limit=1))

    def _lp_legacy_is_default(self):
        """Does the company's published leave route still say exactly what
        the seed laid (two steps: their manager when the kind asks for a
        manager, then the HR lead when it asks for HR)? Titles and safeguards
        are ignored. Used by P2 to decide automatic adoption (LS3)."""
        self.ensure_one()
        workflow = self._lp_legacy_workflow()
        version = workflow.published_version_id if workflow else None
        if not version:
            return False
        steps = D.normalise(version.definition)['steps']
        if len(steps) != 2:
            return False

        def who(step):
            return {k: v for k, v in (step.get('who') or {}).items()
                    if v not in (None, False, '')}

        def condition(step, values):
            cond = step.get('condition') or {}
            return (cond.get('fact') == 'validation_type'
                    and cond.get('op') == 'in'
                    and isinstance(cond.get('value'), (list, tuple))
                    and set(cond['value']) == set(values))

        first, second = steps
        return bool(
            who(first) == {'mode': 'manager'}
            and condition(first, ('manager', 'both'))
            and not first.get('min_amount')
            and who(second) == {'mode': 'role', 'role': 'hr_lead',
                                'scope': 'company'}
            and condition(second, ('hr', 'both'))
            and not second.get('min_amount'))

    def _lp_adopt(self):
        """Switch a company's leave onto its approval paths. Idempotent."""
        Seed = self.env['biz.approval.seed']
        Path = self.env['pb.leave.path'].sudo()
        for company in self.sudo():
            company._lp_ensure_company()
            if not company._lp_engine_managed():
                self.env['hr.leave']._approval_seed_default(company)
                if not company._lp_engine_managed():
                    raise UserError(_(
                        "Time off approvals could not be switched on for "
                        "%s.", company.name))
            Seed.fill_role_from_group(company, 'hr_lead', OFFICER_GROUP)
            paths = Path.search([('company_id', '=', company.id)]).filtered(
                lambda p: p.ready_key != 'none')
            paths._lp_publish()
            paths._lp_bind()
            if not company.pb_lp_adopted:
                company.write({'pb_lp_adopted': True})
        return True

    def _lp_unadopt(self):
        """Back to the company's own leave route: the path bindings end (kept
        as history), the routes stay as they were."""
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        for company in self.sudo():
            if process:
                self.env['biz.approval.binding'].sudo().search([
                    ('company_id', '=', company.id),
                    ('process_id', '=', process.id),
                    ('kind_key', '=like', KIND_PREFIX + '%'),
                    ('active', '=', True)]).write({'active': False})
            if company.pb_lp_adopted:
                company.write({'pb_lp_adopted': False})
        return True


class HrLeaveTypeLeavePaths(models.Model):
    _inherit = 'hr.leave.type'

    @api.model_create_multi
    def create(self, vals_list):
        kinds = super().create(vals_list)
        kinds._lp_ensure_rows()
        return kinds

    def write(self, vals):
        result = super().write(vals)
        if 'leave_validation_type' in vals and not _mirroring(self.env):
            self._lp_mirror_in(vals['leave_validation_type'])
        return result

    def _lp_ensure_rows(self):
        """A main row in every company that can see each kind."""
        Company = self.env['res.company'].sudo()
        Path = self.env['pb.leave.path']
        Use = _quiet(self.env['pb.leave.path.use'].sudo())
        for kind in self.sudo():
            companies = kind.company_id or Company.search([])
            done = Use.search([('leave_type_id', '=', kind.id),
                               ('unit_key', '=', False)]).company_id
            for company in companies - done:
                ready = Path._lp_ensure_ready(company)
                Use.create({
                    'company_id': company.id,
                    'leave_type_id': kind.id,
                    'path_id': ready[VALIDATION_TO_READY.get(
                        kind.leave_validation_type or 'hr', 'hr')].id,
                })
        return True

    def _lp_mirror_in(self, value):
        """A write to "who approves it" on the kind moves every company's
        main path to the matching ready-made one — except an own path,
        which already says "the HR team" when the kind says `hr`."""
        target = VALIDATION_TO_READY.get(value or 'hr', 'hr')
        Path = self.env['pb.leave.path']
        Use = _quiet(self.env['pb.leave.path.use'].sudo())
        for use in Use.search([('leave_type_id', 'in', self.ids),
                               ('unit_key', '=', False)]):
            current = use.path_id
            if current.ready_key == target:
                continue
            if not current.ready_key and target == 'hr':
                continue
            ready = Path._lp_ensure_ready(use.company_id)
            use.write({'path_id': ready[target].id})
        return True
