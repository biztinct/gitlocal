"""Application history. Identity edges never grant permission to read a role."""
from collections import defaultdict
from copy import deepcopy
from datetime import timedelta
import unicodedata

from psycopg2.errors import LockNotAvailable, SerializationFailure

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from .hiring_common import as_id
from .email_log import pending_candidate_mail


PRIVATE = {'pb_merged_into_id', 'pb_merged_elsewhere', 'pb_merge_history',
           'pb_same_person_id', 'pb_different_ids', 'pb_separate_email', 'pb_confirmed_ids',
           'pb_name_key', 'pb_bank_from_merge'}


def _name_key(name):
    folded = unicodedata.normalize('NFKD', (name or '').casefold().replace('đ', 'd'))
    return ' '.join(sorted(''.join(c for c in folded if not unicodedata.combining(c)).split()))


class Applicant(models.Model):
    _inherit = 'hr.applicant'

    _person_email_idx = models.Index('(company_id, email_normalized)')
    pb_name_key = fields.Char(string='Name for matching', compute='_compute_pb_name_key',
                              store=True, groups='base.group_system')
    # An extra edge is needed when both legacy pointers already lead out of scope.
    pb_confirmed_ids = fields.Many2many('hr.applicant', 'pb_hiring_confirmed_rel', 'app_id', 'other_id',
                                        string='Confirmed applications', copy=False, groups='base.group_system')

    @api.depends('partner_name')
    def _compute_pb_name_key(self):
        for app in self:
            app.pb_name_key = _name_key(app.partner_name) or False

    pb_merged_into_id = fields.Many2one('hr.applicant', string='Merged into', index='btree_not_null',
                                        ondelete='restrict', copy=False, readonly=True)
    pb_bank_from_merge = fields.Boolean(string='Kept in the Resume bank', copy=False, readonly=True)
    pb_merged_elsewhere = fields.Boolean(string='Merged into another role', copy=False, readonly=True)
    pb_merge_history = fields.Json(string='Merge history', copy=False, readonly=True,
                                   groups='base.group_system')
    pb_different_ids = fields.Many2many('hr.applicant', 'pb_hiring_different_rel', 'app_id', 'other_id',
                                        string='Different people', copy=False, groups='base.group_system')
    pb_separate_email = fields.Boolean(string='Shared email address', copy=False, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        # A public intake may create under sudo with caller-supplied defaults.
        if (any('default_' + key in self.env.context for key in PRIVATE)
                or (not self.env.su and any(PRIVATE.intersection(vals) for vals in vals_list))):
            raise AccessError(_('Use Applications to link people.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and PRIVATE.intersection(vals):
            raise AccessError(_('Use Applications to link people.'))
        if set(vals).intersection({'active', 'stage_id', 'job_id', 'pb_requisition_id', 'company_id'}) \
                and 'pb_merged_into_id' not in vals:
            self._pb_require_unmerged()
        result = super().write(vals)
        edited = {'categ_ids', 'talent_pool_ids', 'pb_cv_skill_ids'}.intersection(vals)
        if edited:
            # sudo: after a permitted edit, retire only the membership ids
            # removed from this application. Adding one back is a new choice.
            for app in self.sudo().with_context(active_test=False):
                if not app.pb_merge_history:
                    continue
                history = deepcopy(app.pb_merge_history)
                for log in history:
                    additions = log.get('memberships', {})
                    for field in edited.intersection(additions):
                        current = set(app[field].ids)
                        additions[field] = [i for i in additions[field] if i in current]
                if history != app.pb_merge_history:
                    app.write({'pb_merge_history': history})
        return result

    def _pb_require_unmerged(self):
        if any(a.pb_merged_into_id for a in self):
            raise UserError(_('This application has already been merged.'))

    def _pb_retention_protected(self):
        return 'merged' if self.pb_merged_into_id else super()._pb_retention_protected()

    def _pb_anonymise(self):
        self.ensure_one()
        # sudo: erase the entire merge and its private undo data together.
        app = self.sudo().with_context(active_test=False)
        if app.pb_merged_into_id and not app.pb_merged_into_id.pb_anonymised_on:
            raise UserError(_('Remove the person from the application you kept.'))
        children = app.search([('pb_merged_into_id', '=', app.id)])
        app.write({'pb_merge_history': False, 'pb_bank_from_merge': False, 'pb_different_ids': [fields.Command.clear()],
                   'pb_confirmed_ids': [fields.Command.clear()]})
        app.search([('pb_confirmed_ids', 'in', app.ids)]).write({
            'pb_confirmed_ids': [fields.Command.unlink(app.id)]})
        app.search([('pb_different_ids', 'in', app.ids)]).write({
            'pb_different_ids': [fields.Command.unlink(app.id)]})
        app.pb_agency_submission_ids.write({
            'candidate_name': _('Candidate'), 'candidate_email': False, 'candidate_phone': False,
            'candidate_location': False, 'note': False})
        result = super()._pb_anonymise()
        for child in children:
            child._pb_anonymise()
        return result

    def _pb_lock_people(self):
        """Same waiting lock as role edits. A concurrent winner invalidates the preview."""
        cr = self.env.cr
        try:
            with cr.savepoint(flush=False):
                self.pb_requisition_id._pb_lock_reach()
                cr.execute('SHOW lock_timeout')
                timeout, = cr.fetchone()
                cr.execute("SET LOCAL lock_timeout = '2s'")
                cr.execute('SELECT id FROM hr_applicant WHERE id IN %s ORDER BY id FOR UPDATE',
                           [tuple(self.ids)])
                found = len(cr.fetchall())
                cr.execute("SELECT set_config('lock_timeout', %s, true)", [timeout])
        except (LockNotAvailable, SerializationFailure):
            raise UserError(_('Someone else changed these applications. Open them again.')) from None
        if found != len(self):
            raise UserError(_('Someone else changed these applications. Open them again.'))
        self.invalidate_recordset()


class Hiring(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _person_role_query(self, role_id=None):
        """Same reader rules and cover scope as the Applicants register.
        Confidential links are limited to the assigned recruiter or lead."""
        roles = self.env['pb.hiring.requisition']
        domain = [('company_id', 'in', self.env.companies.ids)]
        if self.env.user.share or not self._can_recruit():
            return None
        if role_id:
            domain.append(('id', '=', role_id))
        covered = self._cover_scope()
        if covered:
            # sudo: stand-ins may only see their assigned recruiters' roles.
            roles = roles.sudo()
            domain.append(('recruiter_id', 'in', covered))
        elif not self._can_write():
            domain.extend(['|', ('is_confidential', '=', False), ('recruiter_id', '=', self.env.uid)])
        return roles._search(domain)

    def _person_roles(self, role_id=None):
        query = self._person_role_query(role_id)
        return self.env['pb.hiring.requisition'].browse(list(query) if query is not None else [])

    def _person_edit_roles(self):
        if self.env.user.share or not self._can_recruit():
            raise AccessError(_('This candidate is on a role you are not part of.'))
        return self._person_roles()

    def _person_groups(self, ids, roles=None, *, cards=False):
        """Walk the page together. A NULL id represents an address to look
        up once, even for 200 identical cards. Its members get an email edge
        only if fewer than three distinct visible names use the address.
        Explicit links and merge history are independent of that decision.
        """
        groups = defaultdict(set)
        if not ids:
            return groups
        if cards:
            query = self._person_role_query()
            if query is None:
                return groups
            scope = query.subselect()
        elif roles:
            scope = SQL('%s', tuple(roles.ids))
        else:
            return groups
        self.env['pb.hiring.requisition'].flush_model(['company_id'])
        self.env['hr.applicant'].flush_model([
            'pb_requisition_id', 'pb_anonymised_on', 'company_id', 'email_normalized', 'pb_name_key',
            'pb_same_person_id', 'pb_merged_into_id', 'pb_separate_email', 'pb_confirmed_ids'])
        # UNION deduplicates each (application, arrival kind) across all roots.
        # Separate indexed arms avoid an OR join over every pair of applicants.
        # OFFSET 0 keeps the order fixed: the few linked ids first, then each one
        # by primary key. Without table statistics (new database, bulk import)
        # the planner otherwise reads every visible applicant once per card.
        # PostgreSQL overestimates the recursion, so it compiles the query first
        # (JIT): seconds of work for a read of about ten milliseconds. Off until this
        # transaction ends: its other reads are small and lose nothing.
        self.env.cr.execute('SET LOCAL jit = off')
        rows = self.env.execute_query(SQL("""
            WITH RECURSIVE visible AS NOT MATERIALIZED (
                SELECT a.id, a.company_id, a.pb_same_person_id, a.pb_merged_into_id,
                       a.email_normalized, a.pb_name_key, a.pb_separate_email
                  FROM hr_applicant a JOIN pb_hiring_requisition r
                    ON r.id = a.pb_requisition_id AND r.company_id = a.company_id
                 WHERE r.id IN %s AND a.pb_anonymised_on IS NULL
            ), walk(id, company_id, email) AS (
                SELECT id, company_id, NULL::varchar FROM visible WHERE id IN %s
                UNION
                SELECT step.* FROM walk w
                CROSS JOIN LATERAL (
                    SELECT NULL::integer, a.company_id, a.email_normalized
                      FROM visible a WHERE a.id = w.id AND a.email_normalized <> ''
                       AND NOT COALESCE(a.pb_separate_email, false)
                    UNION ALL
                    SELECT b.id, b.company_id, NULL::varchar FROM (
                          SELECT pb_same_person_id AS target FROM hr_applicant WHERE id = w.id
                          UNION ALL SELECT pb_merged_into_id FROM hr_applicant WHERE id = w.id
                          UNION ALL SELECT id FROM hr_applicant WHERE pb_same_person_id = w.id
                          UNION ALL SELECT id FROM hr_applicant WHERE pb_merged_into_id = w.id
                          UNION ALL SELECT other_id FROM pb_hiring_confirmed_rel WHERE app_id = w.id
                          UNION ALL SELECT app_id FROM pb_hiring_confirmed_rel WHERE other_id = w.id
                          OFFSET 0
                      ) edges CROSS JOIN LATERAL (
                          SELECT v.id, v.company_id FROM visible v
                           WHERE v.id = edges.target AND v.company_id = w.company_id OFFSET 0
                      ) b
                     WHERE w.id IS NOT NULL
                    UNION ALL
                    SELECT unnest(array_agg(m.id) FILTER (WHERE NOT COALESCE(m.pb_separate_email, false))),
                           w.company_id, w.email
                      FROM visible m
                     WHERE w.id IS NULL AND m.company_id = w.company_id AND m.email_normalized = w.email
                    HAVING count(DISTINCT m.pb_name_key) < 3
                ) step
            )
            SELECT a.id, w.company_id, w.email, a.pb_same_person_id, a.pb_merged_into_id,
                   ARRAY(SELECT other_id FROM pb_hiring_confirmed_rel WHERE app_id = a.id)
              FROM walk w JOIN hr_applicant a ON a.id = w.id
        """, scope, tuple(ids)))
        return self._person_components(ids, rows, cards)

    @staticmethod
    def _person_components(ids, rows, cards):
        # Build each component once, including explicit edges through archived
        # history. Never traverse a pointer unless its endpoint was authorised.
        companies = {key: company for key, company, *_ in rows}
        edges, emails, merged = defaultdict(set), {}, set()
        for key, company, email, same, parent, extra in rows:
            if parent:
                merged.add(key)
            if email:
                same_email = emails.setdefault((company, email), key)
                edges[key].add(same_email)
                edges[same_email].add(key)
            for other in (same, parent, *extra):
                if companies.get(other) == company:
                    edges[key].add(other)
                    edges[other].add(key)
        groups = defaultdict(set)
        for root in ids:
            if root in groups or root not in companies:
                continue
            todo, seen = [root], set()
            while todo:
                key = todo.pop()
                if key not in seen:
                    seen.add(key)
                    todo.extend(edges[key] - seen)
            members = seen - merged if cards else seen
            for key in seen:
                groups[key] = members
        return groups

    def _person_marks(self, cards):
        if not cards:
            return
        groups = self._person_groups([c['id'] for c in cards], cards=True)
        for card in cards:
            count = len(groups[card['id']])
            if count > 1:
                card['applications_label'] = _('%s applications', count)

    def _person_apps(self, ids, roles):
        # sudo: include archived history, scoped to the reader's roles and companies.
        apps = self.env['hr.applicant'].sudo().with_context(
            active_test=False, tracking_disable=True, mail_notrack=True, pb_no_automation=True,
        ).browse(ids).exists()
        for app in apps:
            if (not app.pb_requisition_id or app.pb_requisition_id not in roles
                    or not app.company_id or app.company_id not in self.env.companies
                    or app.pb_requisition_id.company_id != app.company_id):
                raise AccessError(_('This application is not available.'))
            self._require_recruit(app.pb_requisition_id)
        if not apps or len(apps) != len(ids):
            raise AccessError(_('This application is not available.'))
        return apps

    def _person_suggestions(self, app, roles, group):
        # Read shared addresses and phone/profile matches in the already checked role scope.
        domain = [('company_id', '=', app.company_id.id), ('pb_requisition_id', 'in', roles.ids),
                  ('pb_requisition_id.company_id', '=', app.company_id.id),
                  ('pb_anonymised_on', '=', False), ('pb_merged_into_id', '=', False),
                  ('id', 'not in', list(group) + app.pb_different_ids.ids)]
        links = [s.strip().rstrip('/') for s in (app.pb_linkedin, app.linkedin_profile) if s and s.strip()]
        matches = []
        if app.email_normalized:
            matches.append(('email_normalized', '=', app.email_normalized))
        if app.partner_phone_sanitized:
            matches.append(('partner_phone_sanitized', '=', app.partner_phone_sanitized))
        if links:
            urls = links + [s + '/' for s in links]
            matches += [('pb_linkedin', 'in', urls), ('linkedin_profile', 'in', urls)]
        if not matches:
            return app.browse()
        return app.search(domain + ['|'] * (len(matches) - 1) + matches, order='create_date desc, id desc', limit=25)

    def _act_same_person(self, payload):
        roles = self._person_edit_roles()
        app = self._person_apps([as_id(payload.get('applicant_id'))], roles)
        other_id = as_id(payload.get('other_id')) or app.pb_possible_duplicate_id.id or app.pb_same_person_id.id
        if not other_id or other_id == app.id:
            raise UserError(_('Choose another application.'))
        groups = self._person_groups([app.id, other_id], roles)
        members = groups[app.id]
        other = self._person_apps([other_id], roles)
        if other_id not in members and other not in self._person_suggestions(app, roles, members):
            raise UserError(_('Choose another application.'))
        people = self._person_apps(sorted(members | groups[other_id]), roles)
        people._pb_lock_people()
        if (app.company_id != other.company_id or any(
                a.pb_anonymised_on or a.pb_merged_into_id for a in (app, other))):
            raise UserError(_('Choose another application.'))
        if payload.get('undo'):
            # Removing the centre of an old star must leave the others linked.
            detached = other if other_id in members else other.browse()
            rest = people - detached if detached else app
            if detached:
                if detached.pb_merge_history:
                    raise UserError(_('Take the applications apart first.'))
                # Never clear a pointer into a role outside this reader's view.
                if detached.pb_same_person_id in rest:
                    detached.write({'pb_same_person_id': False})
                detached.write({'pb_separate_email': bool(detached.email_normalized and any(
                    a.email_normalized == detached.email_normalized for a in rest)),
                    'pb_confirmed_ids': [fields.Command.unlink(key) for key in rest.ids]})
                rest.write({'pb_confirmed_ids': [fields.Command.unlink(detached.id)]})
                self._person_star(rest, people)
            other.write({'pb_different_ids': [fields.Command.link(i) for i in rest.ids]})
            rest.write({'pb_different_ids': [fields.Command.link(other.id)]})
            rest.filtered(lambda a: a.pb_possible_duplicate_id == other).write({'pb_possible_duplicate_id': False})
            if other.pb_possible_duplicate_id in rest:
                other.write({'pb_possible_duplicate_id': False})
            return {'note': _('These applications are now separate.')}
        if any(a.pb_different_ids & people for a in people):
            raise UserError(_('These applications were marked as different people.'))
        self._person_star(people)
        return {'note': _('Applications linked.')}

    def _person_star(self, apps, visible=None):
        visible = visible if visible is not None else apps
        first = apps[:1]
        for app in apps:
            target = apps[1:2] if app == first else first
            if not app.pb_same_person_id or app.pb_same_person_id in visible:
                app.write({'pb_same_person_id': target.id or False})
            elif target:
                app.write({'pb_confirmed_ids': [fields.Command.link(target.id)]})

    def _person_values(self, app):
        answers = app.pb_form_answers if isinstance(app.pb_form_answers, dict) else {}
        return {
            'phone': app.partner_phone or '', 'location': app.pb_location or '',
            'linkedin': app.pb_linkedin or app.linkedin_profile or '',
            'portfolio': app.pb_portfolio or '',
            'pay': f'{app.salary_expected:,}'.removesuffix('.0') + ' ' + self._pb_expected_currency(app)
                   if app.salary_expected else '',
            'notice': str(answers.get('q_notice') or ''),
        }

    def _future_interview(self, app):
        now = fields.Datetime.now()
        future = app.pb_interview_ids.filtered(
            lambda iv: iv.state == 'scheduled' and iv.start and iv.start > now).sorted('start')[:1]
        if not future:
            return ''
        return _('Cancel or finish the interview for %(role)s on %(date)s before merging.',
                 role=app.pb_requisition_id.title or app.pb_requisition_id.name,
                 date=self._board_when(future.start, 'EEE d MMM y, HH:mm'))

    def _person_row(self, app):
        req = app.pb_requisition_id
        agency = app.pb_agency_vendor_id or app.pb_agency_submission_ids.filtered(
            lambda s: s.state == 'accepted').sorted('submitted_on')[:1].vendor_id
        merged = app.pb_merged_into_id
        date = self._board_when(app.create_date, 'd MMM y, HH:mm')
        return {
            'id': app.id, 'name': app.partner_name or '', 'role': req.title or req.name,
            'name_key': app.pb_name_key or '', 'future': self._future_interview(app),
            'role_id': req.id, 'recruiter': req.recruiter_id.name or '', 'date': _('Applied %s', date),
            'stage': app.stage_id.name or _('No stage yet'), 'result': _('Merged') if merged else (
                _('Hired') if app.application_status == 'hired' else
                _('Not selected') if app.refuse_reason_id else _('Closed') if not app.active else ''),
            'source': agency.name or self._board_source(app) or _('Source unknown'), 'agency': agency.id,
            'merged': bool(merged), 'contact': any(i.state in ('scheduled', 'done', 'no_show')
                                                   for i in app.pb_interview_ids),
            'values': self._person_values(app) if not merged else {},
            'closure': _('Their application for %s will be closed as merged.', req.title or req.name),
        }

    def _person_panel_files(self, app):
        """Only unchanged documents originally on this application qualify.
        The normal per-part sharing policy and file route still apply.
        """
        parent = app.pb_merged_into_id
        if not parent or not app.pb_merged_elsewhere or app.pb_anonymised_on:
            return self.env['ir.attachment']
        evidence = {int(key): snapshot for log in parent.pb_merge_history or []
                    for key, snapshot in log.get('panel_files', {}).items() if snapshot[0] == app.id}
        # sudo: only the old documents, still on the kept application.
        files = self.env['ir.attachment'].sudo().search([
            ('id', 'in', list(evidence)), ('res_model', '=', 'hr.applicant'),
            ('res_id', '=', parent.id)], order='id desc', limit=60)
        return files.filtered(lambda f: evidence[f.id][1:] == [f.checksum, f.name, f.pb_form_key])

    def _person_panel_reader(self, app):
        if (self.env.user.share or app.company_id not in self.env.companies
                or app.pb_anonymised_on or not app.pb_merged_elsewhere):
            return False
        # sudo: check the signed-in user's share on this application only.
        # Feedback links work independently. A panel assignment alone never
        # opens a drawer, and revoking the original share closes it again.
        if not self.env['pb.hiring.share'].sudo().search_count([
                ('applicant_id', '=', app.id), ('user_id', '=', self.env.uid),
                ('active', '=', True)], limit=1):
            return False
        # sudo: only the signed-in interviewer's own current or submitted opinion.
        return self.env['pb.hiring.feedback'].sudo().search_count([
            ('applicant_id', '=', app.id), ('company_id', '=', app.company_id.id),
            ('panel_user_id', '=', self.env.uid), ('state', 'in', ('pending', 'submitted')),
            ('interview_id.state', 'not in', ('cancelled', 'rescheduled'))], limit=1)

    def _person_feedback_links(self, app):
        # sudo: links go only to the assigned internal user on the old role.
        return [{'id': row.id, 'url': '/hiring/my-feedback/%s' % row.id,
                 'label': _('Give feedback for round %s', row.interview_id.round_no or 1)}
                for row in self.env['pb.hiring.feedback'].sudo().search([
                    ('applicant_id', '=', app.id), ('company_id', '=', app.company_id.id),
                    ('panel_user_id', '=', self.env.uid), ('state', '=', 'pending'),
                    ('interview_id.state', 'not in', ('cancelled', 'rescheduled'))])]

    @api.model
    def get_candidate(self, applicant_id):
        app = self._applicant(applicant_id)
        roles = self._person_roles()
        panel_only = app.pb_merged_into_id and app.pb_requisition_id not in roles
        if panel_only and not self._person_panel_reader(app):
            raise AccessError(_('This candidate is on a role you are not part of.'))
        result = super().get_candidate(applicant_id)
        result['duplicate'] = None
        if panel_only:
            # Only the signed-in panellist's own pending feedback links.
            result['my_feedback'] = self._person_feedback_links(app)
            result.update(merged=True, can_move=False, can_recruit=False, can_move_credit=False,
                          family='closed', next={'text': _('Merged')}, reason=_('Merged'),
                          share=None, notes=None, referral_claims=[], referral_line='')
            return result
        if not roles or app.pb_anonymised_on or not app.pb_requisition_id:
            return result
        group = self._person_groups([app.id], roles)[app.id]
        if not group:
            return result
        ordered = app.browse(sorted(group)).sorted(lambda a: (a.create_date, a.id))
        available = ordered.filtered(lambda a: not a.pb_merged_into_id)
        possible = self._person_suggestions(app, roles, group) if not app.pb_merged_into_id else app.browse()
        previous = app.pb_same_person_id or app.pb_possible_duplicate_id
        if previous and (previous in available or previous in possible):
            result['duplicate'] = dict(self._person_row(previous), same=bool(app.pb_same_person_id))
        rows = [self._person_row(a) for a in ordered]
        if len(available) > 1 and not app.pb_merged_into_id:
            waiting = defaultdict(int)
            for owner, _item, _address in pending_candidate_mail(self.env, available):
                waiting[owner.id] += 1
            # sudo: count only checked applications, without reading note
            # contents or file data. Deduplicate memberships after selection.
            notes = {owner.id: count for owner, count in self.env['pb.hiring.note'].sudo().with_context(
                active_test=False)._read_group([('applicant_id', 'in', available.ids)], ['applicant_id'], ['__count'])}
            files = dict(self.env['ir.attachment'].sudo().with_context(active_test=False)._read_group(
                [('res_model', '=', 'hr.applicant'), ('res_id', 'in', available.ids)], ['res_id'], ['__count']))
            for row, owner in zip(rows, ordered):
                if owner.pb_merged_into_id:
                    continue
                pools = self._merge_pools(owner, owner.company_id)
                row.update(waiting=waiting[owner.id], notes=notes.get(owner.id, 0), files=files.get(owner.id, 0),
                           tags=owner.categ_ids.ids, pools=pools.ids, direct_pools=owner.talent_pool_ids.ids)
        suggested = max(available, key=lambda a: (a.stage_id.pb_family == 'done',
                        a.stage_id.pb_family != 'closed' and a.active, a.stage_id.sequence), default=None)
        again = available.filtered(lambda a: a.pb_requisition_id == app.pb_requisition_id
                                   and a.email_normalized and a.email_normalized == app.email_normalized)
        repeat = (len(again) > 1 and again[0] == app and app.pb_requisition_id.state == 'open')
        history = app.pb_merge_history or []
        can_undo = bool(self._can_write() and history and set(history[-1]['ids']) <= group
                        and fields.Datetime.now() <= fields.Datetime.to_datetime(history[-1]['at']) + timedelta(days=30))
        result['applications'] = {
            'rows': rows, 'possible': [self._person_row(a) for a in possible],
            'suggested': suggested.id if suggested else False, 'undo': can_undo,
            'again': _('Applied again on %s', self._board_when(again[-1].create_date, 'd MMM')) if repeat else '',
            'agencies': [s.vendor_id.name for s in app.pb_agency_submission_ids.sorted('submitted_on')],
            'claims': [r.employee_id.name for r in app.pb_referral_ids.sorted('submitted_on')],
        }
        if app.pb_merged_into_id:
            result['my_feedback'] = self._person_feedback_links(app)
            result.update(merged=True, read_only_recruiter=True, can_move=False, can_recruit=False,
                          can_move_credit=False, family='closed',
                          next={'text': _('Merged')}, share=None, notes=None)
            if app.pb_merged_into_id.id in group:
                result['reason'] = _('Merged into %s', app.pb_merged_into_id.partner_name or _('Candidate'))
            else:
                result['reason'] = _('Merged')
        return result
