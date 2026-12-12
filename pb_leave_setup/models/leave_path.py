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
MAX_STEPS = 4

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
]
#: The words a compiled step is titled with (in the company's language).
STEP_TITLES = {
    'manager': _lt('Their manager'),
    'manager2': _lt("Their manager's manager"),
    'head': _lt('Department head'),
    'hr': _lt('The HR team'),
    'payroll': _lt('The payroll team'),
    'person': _lt('A named person'),
}
#: The steps whose person depends on who is asking.
RELATIVE_KINDS = ('manager', 'manager2', 'head')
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

    @api.constrains('name', 'step_ids', 'ready_key', 'division_id', 'active')
    def _check_lp_steps(self):
        for path in self:
            path._lp_check_steps()

    def _lp_check_steps(self):
        """C2, C3, C5, C6 (division only on own paths) — the shape of a path."""
        self.ensure_one()
        path = self
        steps = path.step_ids.sorted(lambda s: (s.sequence, s.id))
        if path.ready_key:
            if path.division_id:
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
            if steps.mapped('kind') != READY_STEPS[path.ready_key] \
                    and not _internal(self.env):
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
            return True
        # C2
        if not steps:
            raise ValidationError(_(
                "Add at least one step. For leave nobody approves, use the "
                "ready-made \"No approval\" path."))
        if len(steps) > MAX_STEPS:
            raise ValidationError(_("A path can have at most four steps."))
        # C3
        kinds = [s.kind for s in steps if s.kind != 'person']
        if len(kinds) != len(set(kinds)):
            raise ValidationError(_("The same step cannot be asked twice."))
        people = [s.user_id.id for s in steps if s.kind == 'person']
        if len(people) != len(set(people)):
            raise ValidationError(_("The same person cannot be asked twice."))
        # C5
        if path.active:
            mine = path._lp_signature()
            for other in self.sudo().search([
                    ('company_id', '=', path.company_id.id),
                    ('id', '!=', path.id)]):
                if (other.division_id == path.division_id
                        and other._lp_signature() == mine):
                    raise ValidationError(_(
                        "This asks the same people as \"%s\". Use that path "
                        "instead.", other.name))
        return True

    def _lp_signature(self):
        """The people a path asks, in order: the kinds, with the person of a
        "named person" step. Two paths with the same one ask the same people."""
        self.ensure_one()
        return tuple(
            (s.kind, s.user_id.id if s.kind == 'person' else 0)
            for s in self.step_ids.sorted(lambda s: (s.sequence, s.id)))

    # ============================================================ lifecycle
    @api.model_create_multi
    def create(self, vals_list):
        if not _internal(self.env):
            for vals in vals_list:
                if vals.get('ready_key'):
                    raise ValidationError(_(
                        "The ready-made paths cannot be changed or removed."))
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
            if ready and (set(vals) & {'name', 'step_ids', 'division_id'}
                          or ('active' in vals and not vals['active'])):
                raise ValidationError(_(
                    "The ready-made paths cannot be changed or removed."))
        if 'division_id' in vals or ('active' in vals and not vals['active']):
            for path in self:
                changes = ('division_id' in vals and (vals['division_id'] or False)
                           != (path.division_id.id or False))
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
        if version:
            return D.normalise(version.definition)['safeguards']
        return route(
            escalate_days=self.env['hr.leave']._approval_escalate_days(),
            escalate_role='hr_lead')['safeguards']

    def _lp_definition(self):
        """The route this path runs (DESIGN §3): its steps, then the tail.

        Step keys are stable (`s<step id>`, `x_hr`, `x_pay`) so a request in
        flight and the next version name the same step the same way. "No
        approval" never compiles (None)."""
        self.ensure_one()
        if self.ready_key == 'none':
            return None
        W = self._lp_words
        steps, kinds = [], []
        for step in self.step_ids.sorted(lambda s: (s.sequence, s.id)):
            key = 's%d' % step.id
            kinds.append(step.kind)
            if step.kind == 'manager':
                steps.append({
                    'key': key, 'kind': 'approve', 'title': W('manager'),
                    'who': {'mode': 'manager'}, 'min_amount': 0,
                    'condition': {'fact': 'lp_has_manager', 'op': 'eq',
                                  'value': True}})
            elif step.kind == 'manager2':
                steps.append({
                    'key': key, 'kind': 'approve',
                    'title': W('manager2'),
                    'who': {'mode': 'skip'}, 'min_amount': 0,
                    'condition': {'fact': 'lp_has_manager2', 'op': 'eq',
                                  'value': True}})
            elif step.kind == 'head':
                label = W('head')
                steps.append({
                    'key': key, 'kind': 'approve', 'title': label,
                    'who': {'mode': 'adapter', 'slot': 'head',
                            'label': label},
                    'min_amount': 0,
                    'condition': {'fact': 'lp_has_head', 'op': 'eq',
                                  'value': True}})
            elif step.kind == 'hr':
                steps.append(role_step(W('hr'), 'hr_lead', key=key))
            elif step.kind == 'payroll':
                steps.append(role_step(W('payroll'), 'payroll_mgr',
                                       key=key))
            elif step.kind == 'person':
                name = step.user_id.sudo().name or W('person')
                steps.append({
                    'key': key, 'kind': 'approve', 'title': name,
                    'who': {'mode': 'adapter', 'slot': 'person:%d' % step.id,
                            'label': name},
                    'min_amount': 0, 'condition': None})
        if 'hr' not in kinds:
            steps.append(role_step(
                W('hr'), 'hr_lead', key='x_hr',
                condition={'fact': 'lp_extra_hr', 'op': 'eq', 'value': True}))
        if 'payroll' not in kinds:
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
    _order = 'company_id, leave_type_id, division_id, id'

    company_id = fields.Many2one('res.company', required=True, index=True,
                                 ondelete='cascade')
    leave_type_id = fields.Many2one('hr.leave.type', required=True,
                                    index=True, ondelete='cascade',
                                    string='Kind of leave')
    division_id = fields.Many2one('pb.division', index=True,
                                  ondelete='cascade',
                                  string='Part of the business')
    path_id = fields.Many2one('pb.leave.path', required=True, index=True,
                              ondelete='restrict', string='Path')

    # NULLs are distinct in SQL, so the main row needs its own index
    _main_once = models.UniqueIndex(
        '(company_id, leave_type_id) WHERE division_id IS NULL',
        'This kind of leave already has a path here.')
    _exception_once = models.UniqueIndex(
        '(company_id, leave_type_id, division_id) '
        'WHERE division_id IS NOT NULL',
        'This kind of leave already has a path here.')

    @api.constrains('company_id', 'leave_type_id', 'division_id', 'path_id')
    def _check_lp_use(self):
        for use in self:
            # uniqueness, in words (the indexes are the backstop)
            if self.sudo().search_count([
                    ('id', '!=', use.id),
                    ('company_id', '=', use.company_id.id),
                    ('leave_type_id', '=', use.leave_type_id.id),
                    ('division_id', '=', use.division_id.id or False)]):
                raise ValidationError(_(
                    "This kind of leave already has a path here."))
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
            if not use.division_id:
                if use.path_id.division_id:
                    raise ValidationError(_(
                        "A path for one part of the business cannot be a "
                        "kind's main path."))
            else:
                if use.path_id.division_id != use.division_id:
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
            ('division_id', '=', False)], limit=1)

    @api.model
    def effective_path(self, leave_type, company, division=None):
        """The path a request follows: the exception for its part of the
        business, else the kind's main path, else nothing."""
        Use = self.sudo()
        base = [('company_id', '=', company.id),
                ('leave_type_id', '=', leave_type.id)]
        if division:
            row = Use.search(base + [('division_id', '=', division.id)],
                             limit=1)
            if row:
                return row.path_id
        row = Use.search(base + [('division_id', '=', False)], limit=1)
        return row.path_id if row else self.env['pb.leave.path']

    # --------------------------------------------------------------- mirror
    def _lp_check_once(self, company_id, leave_type_id, division_id,
                       exclude=()):
        """One row per (company, kind, part of the business), said in words
        BEFORE the database's unique index would refuse it."""
        if self.sudo().search_count([
                ('id', 'not in', list(exclude)),
                ('company_id', '=', company_id),
                ('leave_type_id', '=', leave_type_id),
                ('division_id', '=', division_id or False)], limit=1):
            raise ValidationError(_(
                "This kind of leave already has a path here."))

    @api.model_create_multi
    def create(self, vals_list):
        seen = set()
        for vals in vals_list:
            mark = (vals.get('company_id'), vals.get('leave_type_id'),
                    vals.get('division_id') or False)
            if mark in seen:
                raise ValidationError(_(
                    "This kind of leave already has a path here."))
            seen.add(mark)
            self._lp_check_once(*mark)
        uses = super().create(vals_list)
        uses._lp_mirror_out({})
        return uses

    def write(self, vals):
        if set(vals) & {'company_id', 'leave_type_id', 'division_id'}:
            for use in self:
                self._lp_check_once(
                    vals.get('company_id', use.company_id.id),
                    vals.get('leave_type_id', use.leave_type_id.id),
                    vals.get('division_id', use.division_id.id),
                    exclude=self.ids)
        before = {use.id: use.path_id for use in self}
        result = super().write(vals)
        if 'path_id' in vals or 'division_id' in vals:
            self._lp_mirror_out(before)
        return result

    def unlink(self):
        for use in self.filtered(lambda u: not u.division_id):
            if self.sudo().search_count([
                    ('company_id', '=', use.company_id.id),
                    ('leave_type_id', '=', use.leave_type_id.id),
                    ('division_id', '!=', False), ('id', 'not in', self.ids)]):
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
        for use in Use.browse(self.ids).filtered(lambda u: not u.division_id):
            path = use.path_id
            kind = use.leave_type_id
            value = READY_TO_VALIDATION.get(path.ready_key or '', 'hr')
            if kind.leave_validation_type != value:
                _quiet(kind.sudo()).write({'leave_validation_type': value})
            if kind.company_id:
                continue
            old = before.get(use.id)
            others = Use.search([('leave_type_id', '=', kind.id),
                                 ('division_id', '=', False),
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
                                   ('division_id', '=', False)])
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
                               ('division_id', '=', False)]).company_id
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
                               ('division_id', '=', False)]):
            current = use.path_id
            if current.ready_key == target:
                continue
            if not current.ready_key and target == 'hr':
                continue
            ready = Path._lp_ensure_ready(use.company_id)
            use.write({'path_id': ready[target].id})
        return True
