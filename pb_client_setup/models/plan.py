import json
import logging
from uuid import uuid4

from markupsafe import Markup
from psycopg2.errors import UniqueViolation
from werkzeug.urls import url_encode

from odoo import Command, api, fields, models, tools
from odoo.exceptions import AccessError, ConcurrencyError, UserError, ValidationError
from odoo.tools import email_normalize

_TEAM = dict(apply_mode='team', apply_user_id=False, apply_mode_user_id=False, apply_mode_date=False,
             apply_guard=False, apply_reset_reason=False, apply_ended_at=False)
_MANAGER = 'pb_client_setup.group_cs_manager'
LINK_HOURS = 24
_logger = logging.getLogger(__name__)


# The client band, progress count and importer share the same destinations.
START_FILL = {
    'pay': ('PY-06', 'PY-07', 'PY-08', 'PY-13', 'NS-12', 'AT-06'),
    'people': ('PE-02', 'PE-17', 'WF-08'),
    'calendar': ('WF-05', 'WF-01'),
    'confirmed': ('PE-01', 'PE-03', 'PE-04', 'PE-05', 'PE-06', 'OP-15'),
}
# Pay questions join the file group only when an actual answer is available.
START_KEYS = frozenset(key for source, keys in START_FILL.items() if source != 'pay' for key in keys)


class SetupArea(models.Model):
    _name = 'pb.cs.area'
    _description = 'Set-up topic'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    description = fields.Char(required=True, translate=True)
    icon = fields.Char(required=True)
    sequence = fields.Integer()
    fixed = fields.Boolean()
    selected_by_default = fields.Boolean()


class SetupQuestion(models.Model):
    _name = 'pb.cs.question'
    _description = 'Set-up question'
    _order = 'sequence, id'

    area_id = fields.Many2one('pb.cs.area', required=True, ondelete='restrict', index=True)
    name = fields.Char(required=True, translate=True)
    example = fields.Text(required=True, translate=True)
    detail = fields.Text(required=True, translate=True)
    sequence = fields.Integer()
    active = fields.Boolean(default=True)
    shape = fields.Selection([('choice', 'Choice'), ('list', 'List'), ('rules', 'Rules'),
                              ('path', 'Approval path'), ('file', 'File'), ('words', 'In your own words')],
                             required=True)
    adapter_key = fields.Char()
    hidden_from_client = fields.Boolean()
    retired_into = fields.Many2one('pb.cs.question', ondelete='restrict')
    bank_key = fields.Char(index=True)
    band = fields.Selection([('files', 'From your files'), ('usual', 'Usual choice ready'),
                             ('own', 'Your answer'), ('later', 'Can wait')],
                            required=True, default='own', string='Question group')
    fill_source = fields.Selection([('basics', 'Company basics'), ('people', 'People'),
                                    ('calendar', 'Calendar'), ('shifts', 'Shifts'),
                                    ('pay', 'Pay'), ('handbook', 'Handbook')], string='Answer source')
    answer_hint = fields.Text(translate=True)
    editor = fields.Selection([('shifts', 'Shifts'), ('late', 'Late arrivals'), ('payday', 'Pay day')])
    process_key = fields.Char(index=True)
    applies_to_id = fields.Many2one('pb.cs.area', ondelete='restrict')
    _bank_key_once = models.Constraint('unique(bank_key)', 'Each catalogue question needs its own place.')

    def _answer_band(self):
        """Client heading and order within a topic. Keep the full band on the Plan."""
        self.ensure_one()
        if self.band == 'files':
            return ('files', 0) if self.bank_key in START_KEYS else ('own', 1)
        if self.band == 'usual':
            return 'own', 2
        if self.band == 'own':
            return 'own', 3
        return 'later', 4

    def _answer_order(self):
        band, rank = self._answer_band()
        return band == 'later', self.area_id.sequence, self.area_id.id, rank, self.sequence, self.id

    def _unavailable_paths(self):
        paths = self.filtered('process_key')
        if not paths or 'biz.approval.process' not in self.env:
            return paths
        available = set(self.env['biz.approval.process'].sudo().search([
            ('key', 'in', paths.mapped('process_key')), ('covered_by_key', '=', False)
        ]).filtered('connected').mapped('key'))
        return paths.filtered(lambda q: q.process_key not in available)

    @api.model
    def _in_plan(self, plan, areas, *, enabled=None):
        questions = self.search([('area_id', 'in', areas.ids), ('retired_into', '=', False),
                                 ('hidden_from_client', '=', False)])
        questions -= questions._unavailable_paths()
        if enabled is None:
            enabled = plan.area_ids.filtered('enabled').area_id
        return questions._for_topics(areas, enabled=enabled)

    def _for_topics(self, topics, *, enabled=None):
        # Editing lists all topics, but approval paths follow the enabled ones.
        if enabled is None:
            enabled = topics
        return self.filtered(lambda q: q.area_id in topics and (
            not q.process_key or not q.applies_to_id or q.applies_to_id in enabled))


class SetupContact(models.Model):
    _name = 'pb.cs.contact'
    _description = 'Set-up contact'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    email = fields.Char(required=True)
    user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)
    invited_at = fields.Datetime(readonly=True, copy=False)
    _email_once = models.Constraint('unique(plan_id, email)', 'This person is already on the plan.')
    _user_once = models.Constraint('unique(user_id)', 'Each client sign-in belongs to one plan.')

    def _make_sign_in(self, destination):
        self.ensure_one()
        users = self.env['res.users'].sudo().with_context({}, no_reset_password=True)
        if self.user_id or users.with_context(active_test=False).search_count([('login', '=ilike', self.email)], limit=1):
            raise UserError(self.env._('This email already has a sign-in. Use a separate email for client set-up.'))
        group = self.env.ref('pb_client_setup.group_cs_client')
        company = self.plan_id.company_id
        user = users.create({'login': self.email, 'email': self.email, 'name': self.name,
                             'company_id': company.id, 'company_ids': [Command.set(company.ids)],
                             'group_ids': [Command.set(group.ids)], 'lang': self.env.lang})
        if not user.share or user._has_group('base.group_user'):
            raise ValidationError(self.env._('The restricted sign-in could not be created.'))
        super().write({'user_id': user.id})
        partner = user.partner_id
        partner.signup_prepare(signup_type='signup')
        return partner._get_signup_url_for_action(url=destination)[partner.id]

    def _new_sign_in_link(self):
        """A link to choose a new password. The old password works until it is used."""
        self.ensure_one()
        user = self.user_id.sudo()
        if not self.invited_at or not user:
            raise UserError(self.env._('Press Send first. That creates this person\'s sign-in.'))
        if (not user.active or not user.share or user.company_ids != self.plan_id.company_id
                or not user._has_group('pb_client_setup.group_cs_client')):
            raise UserError(self.env._('This sign-in cannot be used for client set-up any more.'))
        partner = user.partner_id
        # A different link type also ends an unused invitation.
        partner.signup_prepare(signup_type='reset')
        query = url_encode({'db': self.env.cr.dbname, 'redirect': '/client-setup',
                            'token': partner._generate_signup_token(expiration=LINK_HOURS)})
        return '%s/web/reset_password?%s' % (partner.get_base_url().rstrip('/'), query)


class PlanArea(models.Model):
    _name = 'pb.cs.plan.area'
    _description = 'Topic in a set-up plan'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    area_id = fields.Many2one('pb.cs.area', required=True, ondelete='restrict')
    enabled = fields.Boolean()
    review_round = fields.Integer(copy=False, default=0)
    owner_id = fields.Many2one('pb.cs.contact', ondelete='restrict')
    _area_once = models.Constraint('unique(plan_id, area_id)', 'A topic can appear only once in a plan.')

    @api.constrains('plan_id', 'area_id', 'enabled', 'owner_id')
    def _check_scope(self):
        for row in self:
            if row.area_id.fixed and not row.enabled:
                raise ValidationError(self.env._('This topic is always needed.'))
            if row.owner_id and row.owner_id.plan_id != row.plan_id:
                raise ValidationError(self.env._('Choose a person on this plan.'))


class SetupPlan(models.Model):
    _name = 'pb.cs.plan'
    _description = 'Client set-up plan'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', index=True)
    mode = fields.Selection([('client', 'The client'), ('analyst', 'Our analyst')], required=True, default='client')
    apply_mode = fields.Selection([
        ('team', 'Our team checks all'),
        ('everyday', "Client's administrator, everyday questions"),
        ('all', "Client's administrator, all questions"),
    ], required=True, default='team', copy=False)
    apply_user_id = fields.Many2one('res.users', ondelete='restrict', copy=False, index=True)
    apply_mode_user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)
    apply_mode_date = fields.Datetime(copy=False)
    apply_guard = fields.Json(copy=False, groups='base.group_system', exportable=False, prefetch=False)
    apply_reset_reason = fields.Char(copy=False)
    apply_ended_at = fields.Datetime(copy=False)
    analyst_id = fields.Many2one('res.users', ondelete='restrict')
    notified_analyst_id = fields.Many2one('res.users', ondelete='set null', copy=False)
    main_contact_id = fields.Many2one('pb.cs.contact', ondelete='restrict')
    contact_ids = fields.One2many('pb.cs.contact', 'plan_id')
    area_ids = fields.One2many('pb.cs.plan.area', 'plan_id')
    omitted_ids = fields.Many2many('pb.cs.question', string='Questions left out')
    _company_once = models.Constraint('unique(company_id)', 'This company already has a set-up plan.')

    @api.model
    def _client_apply_on(self):
        # Never use an RPC context flag to decide whether the schema is ready.
        return self.env.registry.ready and self.env['ir.config_parameter'].sudo().get_param(
            'pb_client_setup.client_apply') == '1'

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        for key in _TEAM:
            values.pop(key, None)
        return values

    def _read_format(self, fnames, load='_classic_read'):
        rows = super()._read_format(fnames, load=load)
        if 'apply_guard' in fnames:
            for row in rows:
                row['apply_guard'] = False
        return rows

    def _check_group_fields(self, grouping_sets, aggregates):
        if (any('apply_guard' in spec for group in grouping_sets for spec in group)
                or any('apply_guard' in spec for spec in aggregates)):
            raise AccessError(self.env._('This sign-in check cannot be exported.'))

    @api.model
    def _read_group(self, domain, groupby=(), aggregates=(), having=(), offset=0, limit=None, order=None):
        self._check_group_fields([groupby], aggregates)
        return super()._read_group(domain, groupby, aggregates, having, offset, limit, order)

    @api.model
    def _read_grouping_sets(self, domain, grouping_sets, aggregates=(), *args, **kwargs):
        self._check_group_fields(grouping_sets, aggregates)
        return super()._read_grouping_sets(domain, grouping_sets, aggregates, *args, **kwargs)

    def _export_rows(self, fields, *, _is_toplevel_call=True):
        if any(path and path[0] == 'apply_guard' for path in fields):
            raise AccessError(self.env._('This sign-in check cannot be exported.'))
        return super()._export_rows(fields, _is_toplevel_call=_is_toplevel_call)

    @api.model_create_multi
    def create(self, vals_list):
        if any(_TEAM.keys() & vals.keys() for vals in vals_list):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        # Explicit values win over context and saved defaults, including on import.
        return super().create([dict(vals, **_TEAM) for vals in vals_list])

    def write(self, vals):
        if _TEAM.keys() & vals.keys():
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        if not self._client_apply_on() or not {'mode', 'company_id'}.intersection(vals):
            return super().write(vals)
        self.check_access('write')
        for plan in self.sorted('id'):
            plan._lock_for_change()
            if vals.get('company_id', plan.company_id.id) != plan.company_id.id:
                plan._revoke_application('company')
            elif vals.get('mode', plan.mode) != 'client':
                plan._revoke_application('mode')
            super(SetupPlan, plan).write(vals)
        return True

    def _ineligible(self, user):
        if not user or not user.active:
            return 'archived'
        if self.company_id not in user.company_ids:
            return 'company'
        if user._has_group('base.group_system'):
            return 'full'
        if 'pb_must_change_password' in user._fields and user.pb_must_change_password:
            return 'own-password'
        if (user.share or not user._has_group('base.group_user') or not user._has_group(_MANAGER)
                or user._has_group('pb_client_setup.group_cs_client') or not user.login_date):
            return 'role'
        return False

    def _giver_eligible(self):
        owner = self.apply_mode_user_id.sudo()
        return (owner and owner.active and not owner.share and owner._has_group('base.group_system')
                and self.company_id in owner.company_ids)

    def _sign_in_check(self, user):
        user.ensure_one()
        user.flush_recordset(['login', 'partner_id'])
        user.partner_id.flush_recordset(['email'])
        # Read and lock both rows together. Keep the stored values out of the record cache.
        self.env.cr.execute("""
            SELECT u.id, u.login, p.id, p.email, u.password, to_jsonb(u)->>'totp_secret'
              FROM res_users u JOIN res_partner p ON p.id = u.partner_id
             WHERE u.id = %s FOR SHARE OF u, p
        """, [user.id])
        row = self.env.cr.fetchone()
        return tools.hmac(self.sudo().env, 'client-setup-sign-in', json.dumps(row)) if row and row[4] else False

    def _eligible_managers(self, *, selecting=None):
        users = self.env['res.users'].sudo().with_context({}, active_test=True).search([
            ('company_ids', 'in', self.company_id.ids), ('share', '=', False),
            ('id', 'in', self.env.ref(_MANAGER).sudo().all_user_ids.ids)], order='name, id')
        contacts = self.env['pb.cs.contact'].sudo().search([('user_id', 'in', users.ids)]).user_id
        candidates = users - contacts
        if selecting is not None:
            candidates = candidates.filtered(lambda u: u.id == selecting)
            if candidates and self._ineligible(candidates) == 'own-password':
                raise UserError(self._end_reason('own-password'))
        candidates = candidates.filtered(lambda u: not self._ineligible(u))
        if not candidates:
            return candidates
        self.env.cr.execute("SELECT id FROM res_users WHERE id IN %s AND COALESCE(password, '') <> ''",
                            [tuple(candidates.ids)])
        return candidates & candidates.browse([row[0] for row in self.env.cr.fetchall()])

    def _end_reason(self, reason, team=False):
        if team and reason == 'sign-in':
            return self.env._('That person’s sign-in details changed. Choose them again to switch this on.')
        if team and reason == 'attempts':
            return self.env._('Five incorrect passwords were entered. Choose the person again to switch this on.')
        return {
            'own-password': self.env._('This person needs to sign in and choose their own password first.'),
            'sign-in': self.env._('Your sign-in details changed. Ask the Payobook team to switch this on again.'),
            'giver': self.env._('The person who gave permission can no longer manage this site.'),
            'archived': self.env._('The account was archived.'),
            'company': self.env._('The company changed.'),
            'role': self.env._('This person no longer qualifies as a Client Set-up Manager.'),
            'full': self.env._('This person became a full administrator.'),
            'live': self.env._('The site went live.'),
            'mode': self.env._('Our team now fills in the answers.'),
            'attempts': self.env._('Five incorrect passwords. Ask the Payobook team to switch this on again.'),
            'stop': self.env._('The chosen administrator gave up permission.'),
            'team': self.env._('The Payobook team stopped this permission.'),
            'off': self.env._('This option was switched off for the site.'),
        }.get(reason, '')

    def _log_apply_mode(self, value, user, reason=None):
        modes = dict(self._fields['apply_mode']._description_selection(self.env))
        sentence = self.env._('Changed from “%(old)s” to “%(new)s”.', old=modes[self.apply_mode], new=modes[value])
        self.env['pb.settings.source'].with_context({}).sudo().create(dict(
            company_id=self.company_id.id, step_ref='client_setup/apply_mode', origin='manual',
            author_id=self.env.uid, answered_on=fields.Date.today(),
            reader_group_id=self.env.ref('base.group_system').id,
            sentence=' '.join(filter(None, [user.name, sentence, self._end_reason(reason)]))))

    def _record_failures(self, failures):
        super().write({'apply_guard': dict(self.apply_guard, failures=failures)})

    def _revoke_application(self, reason):
        self.ensure_one()
        if self.apply_mode != 'team':
            self._log_apply_mode('team', self.apply_user_id, reason)
            super(SetupPlan, self.sudo()).write(dict(_TEAM, apply_reset_reason=reason, apply_ended_at=fields.Datetime.now()))

    def _set_apply_mode(self, value, target):
        self.ensure_one()
        self.check_access('write')
        self._lock_for_change()
        owner = self.env.user
        if (self.env.su or owner.share or not owner.active or not owner._has_group('base.group_system')
                or self.company_id not in owner.company_ids or not self._client_apply_on() or self._is_live()):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        if value == 'team':
            return self._revoke_application('team')
        if self.mode != 'client' or value not in ('everyday', 'all') or type(target) is not int:
            raise UserError(self.env._('Choose who turns answers into settings.'))
        user = self._eligible_managers(selecting=target)
        check = user and self._sign_in_check(user)
        if not check:
            raise UserError(self.env._('Choose a Client Set-up Manager who has signed in to this company.'))
        self._log_apply_mode(value, user)
        super().write(dict(_TEAM, apply_mode=value, apply_user_id=user.id, apply_mode_user_id=owner.id,
                           apply_mode_date=fields.Datetime.now(), apply_guard={'grant': uuid4().hex, 'check': check}))

    @api.constrains('main_contact_id', 'analyst_id', 'company_id')
    def _check_people(self):
        for plan in self:
            if plan.main_contact_id and plan.main_contact_id.plan_id != plan:
                raise ValidationError(self.env._('Choose a person on this plan.'))
            if plan.analyst_id and (plan.analyst_id.share or not plan.analyst_id.active
                                    or plan.company_id not in plan.analyst_id.company_ids):
                raise ValidationError(self.env._('Choose a member of staff who can work in this company.'))

    @api.model
    def _can_manage_plan(self):
        user = self.env.user
        return user.has_group('base.group_system') or (
            not user.share and user.has_group('base.group_user')
            and user.has_group('pb_client_setup.group_cs_manager'))

    @api.model
    def _admin_plan(self, *, edit=False):
        if not self._can_manage_plan():
            raise AccessError(self.env._('Ask a Client Set-up Manager to open this plan.'))
        # Validate the caller's company before elevating only the plan operation.
        # No generic write ACL on plans, contacts, answers or settings.
        company = self.env.company
        if not self.env.user.has_group('base.group_system'):
            self = self.with_context({'allowed_company_ids': [company.id], 'lang': self.env.lang}).sudo()
        plan = self.search([('company_id', '=', company.id)], limit=1)
        if edit and self._is_live():
            raise UserError(self.env._('Make changes to live settings in Settings.'))
        if not plan:
            try:
                with self.env.cr.savepoint():
                    plan = self.create({'company_id': company.id})
            except UniqueViolation as error:
                if error.diag.constraint_name != 'pb_cs_plan_company_once':
                    raise
                # The winning insert may be newer than this request's snapshot.
                raise ConcurrencyError('A set-up plan was opened concurrently.') from error
        missing = self.env['pb.cs.area'].search([]) - plan.area_ids.area_id
        if missing:
            plan._lock_for_change()
            self.env['pb.cs.plan.area'].create([{'plan_id': plan.id, 'area_id': area.id,
                                                'enabled': area.fixed or area.selected_by_default} for area in missing])
        return plan

    @api.model
    def _is_live(self):
        return bool(self.env['ir.config_parameter'].sudo().get_param('pb_settings.live'))

    def _lock_for_change(self):
        # With repeatable reads a concurrent change now retries the entire request.
        self.ensure_one()
        self.env.cr.execute('UPDATE pb_cs_plan SET id = id WHERE id = %s', [self.id])

    def _question_counts(self, selected):
        can_wait = sum(q._answer_band()[0] == 'later' for q in selected)
        count = len(selected) - can_wait
        if not self._is_live():
            count -= max(0, len(selected.filtered(lambda q: q.adapter_key == 'approval_path')) - 1)
        return count, can_wait

    def _topics(self, contact=None, *, editing=False):
        self.ensure_one()
        areas = self.area_ids.sorted(lambda row: (row.area_id.sequence, row.id))
        if not editing:
            areas = areas.filtered('enabled')
        questions = (self.env['pb.cs.question']._in_plan(self, areas.area_id) if editing
                     else self._question_scope(contact))
        if editing:
            questions -= self._unavailable_questions(questions)
        if contact and not editing and contact != self.main_contact_id:
            areas = areas.filtered(lambda row: (self.mode == 'client' and row.owner_id == contact)
                                   or row.area_id in questions.area_id)
        omitted = set(self.omitted_ids.ids)
        grouped = questions.grouped('area_id')
        approvals = self.env.ref('pb_client_setup.area_approvals')
        topics = []
        for row in areas:
            area = row.area_id
            items = grouped.get(area, questions.browse())
            selected = items.filtered(lambda item: item.id not in omitted)
            count, can_wait = (len(selected), 0) if editing else self._question_counts(selected)
            owner = self.analyst_id if self.mode == 'analyst' else row.owner_id
            topic = {'id': area.id, 'name': area.name, 'description': area.description, 'icon': area.icon,
                     'count': count, 'can_wait': can_wait, 'approvals': area == approvals,
                     'paths': len(selected.filtered('process_key')),
                     'owner': owner.name or '', 'enabled': row.enabled}
            if editing:
                topic.update(fixed=area.fixed, owner_id=row.owner_id.id,
                             questions=[{'id': q.id, 'name': q.name, 'example': q.example, 'detail': q.detail,
                                         'band': q.band, 'removed': q.id in omitted} for q in items])
            topics.append(topic)
        return topics

    def _welcome(self, contact):
        self.ensure_one()
        if not contact or contact.plan_id != self:
            raise AccessError(self.env._('This invitation is not available.'))
        topics = self._topics(contact)
        return {**self._welcome_progress(contact), 'has_upload': self._has_start_files(), 'checks': contact == self.main_contact_id, 'name': contact.name.split()[0], 'company': self.company_id.name, 'topics': topics,
                'total': sum(t['count'] for t in topics), 'paths': sum(t['paths'] for t in topics)}

    @api.model
    def read_plan(self):
        user = self.env.user
        if not self._can_manage_plan() and not user.share and user.has_group('pb_client_setup.group_cs_viewer'):
            company = self.env.company
            plan = self.sudo().search([('company_id', '=', company.id)], limit=1)
            topics = [{'id': row.id, 'name': row.area_id.name, 'enabled': True,
                       'owner': (plan.analyst_id if plan.mode == 'analyst' else row.owner_id).name or '',
                       'questions': []} for row in plan.area_ids if row.enabled]
            preview = plan or self.sudo().new({'company_id': company.id})
            return {'company': company.name, 'readonly': True, 'topics': topics, **preview._set_snapshot()}
        plan = self._admin_plan()
        if plan.apply_user_id and plan._client_apply_on():
            error = plan.sudo()._run_application()
            if error:
                raise UserError(error['error'])
        return plan._snapshot()

    def _journey(self, stage, person=None):
        steps = []
        if not person and self._can_manage_plan():
            steps.append(('plan', self.env._('Plan'), '/bizapp/client-setup-plan'))
        if not self._is_live():
            steps.append(('start', self.env._('Start pack'), '/client-setup/start'))
        steps.extend([
            ('answers', self.env._('My answers') if person else self.env._('Answers'), '/client-setup/answers'),
            ('files', self.env._('Files') if person else self.env._('Requirements'), '/client-setup/requirements'),
        ])
        if person:
            steps.append(('document', self.env._('Review answers'), '/client-setup/requirements?view=document'))
        else:
            steps.append(('configure', self.env._('Configure'), '/bizapp/client-setup-review'))
        if not person or person == self.main_contact_id:
            steps.append(('checks', self.env._('Check examples'), '/client-setup/checks'))
        index = [key for key, _, _ in steps].index(stage)
        links = [dict(label=label, url=url, current=key == stage, number=i + 1)
                 for i, (key, label, url) in enumerate(steps)]
        return dict(steps=links, previous=links[index - 1] if index else None,
                    following=links[index + 1] if index + 1 < len(links) else None)

    def _snapshot(self):
        self.ensure_one()
        topics = self._topics(editing=True)
        if self._is_live():
            self._live_topics(topics)
        # Keep the editable list complete. Its headline follows the client's openable questions.
        welcome = self._welcome(self.main_contact_id) if self.main_contact_id else False
        visible = welcome['topics'] if welcome else self._topics()
        editable = not self._is_live() and self.env.user.has_group('base.group_system')
        pay_files = []
        if self._can_review_pay() and not self._is_live():
            pay_files = [dict(id=u.id, name=u.name, status=u._start_status())
                         for u in self.env['pb.cs.upload'].sudo().search([
                             ('plan_id', '=', self.id), ('current', '=', True), ('kind', '=', 'pay'),
                             ('pay_month', '!=', False)])]
        return {**self._set_snapshot(editable=editable), 'journey': self._journey('plan'), 'pay_files': pay_files,
                'company': self.company_id.name, 'live': self._is_live(), 'mode': self.mode,
                'payai': self._payai_panel(settings=True),
                **self._application_snapshot(editable),
                'can_make_link': not self.env.user.share and self.env.user.has_group('base.group_system'),
                'analyst': self.analyst_id.name or '',
                'topics': topics, 'main': self.main_contact_id.id,
                'people': [{'id': c.id, 'name': c.name, 'sent': bool(c.invited_at),
                            'email': (c.user_id.partner_id.email or c.email) if editable else ''}
                           for c in self.contact_ids],
                'welcome': welcome, 'total': sum(t['count'] for t in visible),
                'can_wait': sum(t['can_wait'] for t in visible)}

    def _application_snapshot(self, editable):
        if not self._client_apply_on():
            return {}
        editable = editable and self.mode == 'client'
        choices = self._eligible_managers() if editable else []
        notice = ''
        if self.apply_ended_at:
            notice = self.env._('Permission ended on %(date)s. %(reason)s',
                                date=self._review_datetime(self.apply_ended_at),
                                reason=self._end_reason(self.apply_reset_reason, team=editable))
        elif self.apply_user_id:
            date = self._review_datetime(self.apply_mode_date)
            if editable:
                notice = self.env._('%(person)s was chosen by %(owner)s on %(date)s.',
                                    person=self.apply_user_id.name, owner=self.apply_mode_user_id.name, date=date)
            else:
                notice = self.env._('%(person)s has had permission since %(date)s.',
                                    person=self.apply_user_id.name, date=date)
        return dict(apply_mode=self.apply_mode, can_change_apply_mode=editable, apply_notice=notice,
                    apply_people=[dict(id=u.id, name=u.name) for u in choices],
                    apply_person=self.apply_user_id.id if editable else False,
                    can_stop=bool(self.apply_user_id and (editable or self.apply_user_id.id == self.env.uid)))

    @api.model
    def change_plan(self, action, key=False, value=False):
        changing_set = action in ('apply_set', 'save_set', 'rename_set', 'delete_set')
        changing_mode = action == 'apply_mode'
        if changing_mode and (self.env.user.share or not self.env.user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        if changing_set and (self.env.user.share or not self.env.user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an administrator can change question sets.'))
        if changing_mode and not self._client_apply_on():
            if value != 'team':
                raise UserError(self.env._('This is not available on this site yet.'))
            return self._admin_plan()._snapshot()
        if changing_mode or action == 'stop_apply':
            scoped = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang})
            plan = scoped._admin_plan(edit=True)
            if changing_mode:
                plan._set_apply_mode(value, key)
            else:
                plan._lock_for_change()
                if not self._client_apply_on() or plan.apply_user_id.id != self.env.uid:
                    raise AccessError(self.env._('Only the chosen administrator can give up permission.'))
                plan._revoke_application('stop')
            return plan._snapshot()
        plan = self._admin_plan(edit=changing_set)
        plan._lock_for_change()
        if changing_set:
            confirm = plan._change_set(action, key, value)
            return dict(plan._snapshot(), confirm_set=confirm)
        if action in ('include_area', 'assign'):
            row = plan.area_ids.filtered(lambda line: line.area_id.id == key)
            if not row:
                raise UserError(self.env._('This topic is not on the plan.'))
            if action == 'include_area':
                if value and not row.enabled and plan._is_live():
                    row.review_round += 1
                row.enabled = bool(value)
            else:
                person = plan.contact_ids.filtered(lambda contact: contact.id == value)
                if value and not person:
                    raise UserError(self.env._('Choose a person on this plan.'))
                row.owner_id = person
        elif action == 'review_area' and plan._is_live():
            plan._review_area(key)
        elif action == 'remind' and plan._is_live():
            plan._remind_people()
        elif action == 'include_question':
            question = plan.env['pb.cs.question'].search([('id', '=', key), ('area_id', 'in', plan.area_ids.area_id.ids)], limit=1)
            if not question or question not in plan.env['pb.cs.question']._in_plan(plan, plan.area_ids.area_id):
                raise UserError(self.env._('This question is not on the plan.'))
            plan.omitted_ids = [Command.unlink(key) if value else Command.link(key)]
        elif action == 'mode' and value in ('client', 'analyst'):
            plan.write({'mode': value, 'analyst_id': (plan.analyst_id or self.env.user).id if value == 'analyst' else False})
        elif action == 'analyst':
            plan.analyst_id = self.env['res.users'].search([('login', '=ilike', str(value).strip()),
                                                           ('share', '=', False), ('company_ids', 'in', plan.company_id.ids)], limit=1)
            if not plan.analyst_id:
                raise UserError(self.env._('Enter the work login of a staff member in this company.'))
        elif action == 'main':
            person = plan.contact_ids.filtered(lambda contact: contact.id == key)
            if not person:
                raise UserError(self.env._('Choose a person on this plan.'))
            plan.main_contact_id = person
        elif action == 'contact':
            name = str(key or '').strip()
            email = email_normalize(value or '')
            if not name or not email:
                raise UserError(self.env._('Enter a name and a valid work email.'))
            if email in plan.contact_ids.mapped('email'):
                raise UserError(self.env._('This person is already on the plan.'))
            person = plan.env['pb.cs.contact'].create({'plan_id': plan.id, 'name': name, 'email': email})
            if not plan.main_contact_id:
                plan.main_contact_id = person
        else:
            raise UserError(self.env._('Please choose an action on the plan.'))
        return plan._snapshot()

    @api.model
    def send_invitations(self):
        plan = self._admin_plan()
        plan._lock_for_change()
        if not plan.main_contact_id:
            raise UserError(self.env._('Add the main contact first.'))
        topics = plan.area_ids.filtered('enabled')
        if plan.mode == 'client' and any(not row.owner_id for row in topics):
            raise UserError(self.env._('Choose a person for each selected topic.'))
        if not any(topic['count'] or topic['can_wait'] for topic in plan._topics()):
            raise UserError(self.env._('Add questions to the plan before sending it.'))
        people = plan.main_contact_id
        if plan.mode == 'client':
            people |= topics.owner_id
        new_people = people.filtered(lambda c: not c.invited_at)
        for contact in new_people:
            link = contact._make_sign_in('/client-setup')
            user = contact.user_id
            recipient = contact.with_context(lang=user.lang)
            welcome = plan.with_context(lang=user.lang)._welcome(recipient)
            body = Markup('<p>%s</p><p>%s</p><ul>%s</ul><p><a href="%s">%s</a></p>') % (
                self.env._('Hello %(name)s,', name=contact.name),
                self.env._('Please help set up Payobook for %(company)s. These are your topics:', company=plan.company_id.name),
                Markup('').join(Markup('<li>%s</li>') % t['name'] for t in welcome['topics']),
                link, self.env._('Choose a password and open your welcome page'))
            plan.env['mail.mail'].sudo().create({'subject': self.env._('Your Payobook set-up invitation'),
                                                 'body_html': body, 'email_to': contact.email, 'auto_delete': True})
            contact.invited_at = fields.Datetime.now()
        new_analyst = plan.mode == 'analyst' and plan.analyst_id != plan.notified_analyst_id
        if new_analyst:
            analyst = plan.analyst_id
            if not analyst.email:
                raise UserError(self.env._('Add a work email for the analyst before sending the plan.'))
            link = plan.company_id.get_base_url().rstrip('/') + '/client-setup/answers'
            translated = self.with_context(lang=analyst.lang).env
            body = Markup('<p>%s</p><p><a href="%s">%s</a></p>') % (
                translated._('Please fill in the set-up questions with %(company)s.', company=plan.company_id.name),
                link, translated._('Open my questions'))
            self.env['mail.mail'].sudo().create({'subject': translated._('Your client set-up questions'),
                                                 'email_to': analyst.email, 'body_html': body, 'auto_delete': True})
            plan.notified_analyst_id = analyst
        return dict(plan._snapshot(), already_sent=not new_people and not new_analyst)

    @api.model
    def new_sign_in_link(self, contact_id):
        user = self.env.user
        if user.share or not user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an administrator can make a new sign-in link.'))
        plan = self._admin_plan()
        plan._lock_for_change()
        contact = plan.contact_ids.filtered(lambda c: c.id == contact_id)
        if not contact:
            raise UserError(self.env._('Choose a person on this plan.'))
        link = contact._new_sign_in_link()
        contact.invited_at = fields.Datetime.now()
        emailed = bool(self.env['ir.mail_server'].sudo().search_count([], limit=1))
        if emailed:
            recipient = contact.with_context(lang=contact.user_id.lang).env
            body = Markup('<p>%s</p><p>%s</p><p><a href="%s">%s</a></p>') % (
                recipient._('Hello %(name)s,', name=contact.name),
                recipient._('Here is a new link for your Payobook set-up. It works for %(hours)s hours.', hours=LINK_HOURS),
                link, recipient._('Choose a new password'))
            self.env['mail.mail'].sudo().create({
                'subject': recipient._('Your new Payobook sign-in link'), 'body_html': body,
                'email_to': contact.user_id.partner_id.email or contact.email, 'auto_delete': True})
        _logger.info('New client set-up sign-in link for contact %s by user %s', contact.id, user.id)
        return dict(plan._snapshot(), new_link=dict(
            id=contact.id, name=contact.name, url=link, hours=LINK_HOURS, emailed=emailed))
