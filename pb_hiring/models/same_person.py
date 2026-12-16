"""Application history. Identity edges never grant permission to read a role."""
from collections import defaultdict
from datetime import timedelta

from psycopg2.errors import LockNotAvailable, SerializationFailure

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL, format_date

from .hiring_common import as_id


PRIVATE = {'pb_merged_into_id', 'pb_merged_elsewhere', 'pb_merge_history',
           'pb_same_person_id', 'pb_different_ids', 'pb_separate_email'}


class Applicant(models.Model):
    _inherit = 'hr.applicant'

    pb_merged_into_id = fields.Many2one('hr.applicant', string='Merged into', index='btree_not_null',
                                        ondelete='restrict', copy=False, readonly=True)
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
        return super().write(vals)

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
        app.write({'pb_merge_history': False, 'pb_different_ids': [fields.Command.clear()]})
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

    def _person_role_query(self):
        """Same reader rules and cover scope as the Applicants register.
        Confidential links are limited to the assigned recruiter or lead."""
        roles = self.env['pb.hiring.requisition']
        domain = [('company_id', 'in', self.env.companies.ids)]
        if self.env.user.share or not self._can_recruit():
            return None
        covered = self._cover_scope()
        if covered:
            # sudo: stand-ins may only see their assigned recruiters' roles.
            roles = roles.sudo()
            domain.append(('recruiter_id', 'in', covered))
        elif not self._can_write():
            domain.extend(['|', ('is_confidential', '=', False), ('recruiter_id', '=', self.env.uid)])
        return roles._search(domain)

    def _person_roles(self):
        query = self._person_role_query()
        return self.env['pb.hiring.requisition'].browse(list(query) if query is not None else [])

    def _person_edit_roles(self):
        if self.env.user.share or not self._can_recruit():
            raise AccessError(_('This candidate is on a role you are not part of.'))
        return self._person_roles()

    def _person_groups(self, ids, roles=None, *, cards=False):
        """One query for the whole page. UNION terminates cycles in legacy
        two-way links. Neither a hidden role nor a removed person can bridge
        two groups. Merged rows are history, never additional live cards."""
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
            'pb_requisition_id', 'pb_anonymised_on', 'company_id', 'email_normalized',
            'pb_same_person_id', 'pb_merged_into_id', 'pb_separate_email'])
        rows = self.env.execute_query(SQL("""
            WITH RECURSIVE visible AS NOT MATERIALIZED (
                SELECT a.id, a.company_id, a.pb_same_person_id, a.pb_merged_into_id,
                       a.email_normalized AS email, a.pb_separate_email AS separate
                  FROM hr_applicant a JOIN pb_hiring_requisition r
                    ON r.id = a.pb_requisition_id AND r.company_id = a.company_id
                 WHERE r.id IN %s AND a.pb_anonymised_on IS NULL
            ), links(root, id) AS (
                SELECT id, id FROM visible WHERE id IN %s
                UNION
                SELECT l.root, b.id FROM links l JOIN visible a ON a.id = l.id
                  JOIN visible b ON b.company_id = a.company_id AND (
                       (b.email = a.email AND a.email <> '' AND NOT COALESCE(a.separate, false)
                        AND NOT COALESCE(b.separate, false)) OR b.id = a.pb_same_person_id
                    OR b.pb_same_person_id = a.id OR b.id = a.pb_merged_into_id
                    OR b.pb_merged_into_id = a.id)
            ) SELECT l.root, l.id FROM links l JOIN visible v ON v.id = l.id
               WHERE NOT %s OR v.pb_merged_into_id IS NULL
        """, scope, tuple(ids), cards))
        for root, other in rows:
            groups[root].add(other)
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
                raise AccessError(_('You cannot change application %s.', app.id))
            self._require_recruit(app.pb_requisition_id)
        if not apps or len(apps) != len(ids):
            raise UserError(_('Someone else changed these applications. Open them again.'))
        return apps

    def _person_suggestions(self, app, roles, group):
        # Read only phone/profile matches in the already checked role scope.
        domain = [('company_id', '=', app.company_id.id), ('pb_requisition_id', 'in', roles.ids),
                  ('pb_requisition_id.company_id', '=', app.company_id.id),
                  ('pb_anonymised_on', '=', False), ('pb_merged_into_id', '=', False),
                  ('id', 'not in', list(group) + app.pb_different_ids.ids)]
        links = [s.strip().rstrip('/') for s in (app.pb_linkedin, app.linkedin_profile) if s and s.strip()]
        matches = []
        if app.partner_phone_sanitized:
            matches.append(('partner_phone_sanitized', '=', app.partner_phone_sanitized))
        if links:
            urls = links + [s + '/' for s in links]
            matches += [('pb_linkedin', 'in', urls), ('linkedin_profile', 'in', urls)]
        if not matches:
            return app.browse()
        return app.search(domain + ['|'] * (len(matches) - 1) + matches, order='create_date, id')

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
                detached.write({'pb_same_person_id': False,
                                'pb_separate_email': bool(detached.email_normalized and any(
                                    a.email_normalized == detached.email_normalized for a in rest))})
                self._person_star(rest)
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

    def _person_star(self, apps):
        first = apps[:1]
        first.write({'pb_same_person_id': apps[1:2].id or False})
        (apps - first).write({'pb_same_person_id': first.id})

    def _person_values(self, app):
        answers = app.pb_form_answers if isinstance(app.pb_form_answers, dict) else {}
        return {
            'phone': app.partner_phone or '', 'location': app.pb_location or '',
            'linkedin': app.pb_linkedin or app.linkedin_profile or '',
            'portfolio': app.pb_portfolio or '',
            'pay': '%s %s' % (app.salary_expected, self._pb_expected_currency(app)) if app.salary_expected else '',
            'notice': str(answers.get('q_notice') or ''),
        }

    def _person_row(self, app):
        req = app.pb_requisition_id
        agency = app.pb_agency_vendor_id or app.pb_agency_submission_ids.filtered(
            lambda s: s.state == 'accepted').sorted('submitted_on')[:1].vendor_id
        merged = app.pb_merged_into_id
        date = format_date(self.env, app.create_date.date(), date_format='d MMM y')
        return {
            'id': app.id, 'name': app.partner_name or '', 'role': req.title or req.name,
            'role_id': req.id, 'recruiter': req.recruiter_id.name or '', 'date': _('Applied %s', date),
            'stage': app.stage_id.name or '', 'result': _('Merged') if merged else (
                _('Hired') if app.application_status == 'hired' else
                _('Not selected') if app.refuse_reason_id else _('Closed') if not app.active else ''),
            'source': agency.name or app.source_id.name or '', 'agency': agency.id,
            'merged': bool(merged), 'contact': any(i.state in ('scheduled', 'done', 'no_show')
                                                   for i in app.pb_interview_ids),
            'values': self._person_values(app) if not merged else {},
            'closure': _('Their application for %s will be closed as merged.', req.title or req.name),
        }

    @api.model
    def get_candidate(self, applicant_id):
        app = self._applicant(applicant_id)
        roles = self._person_roles()
        if app.pb_merged_into_id and app.pb_requisition_id not in roles:
            raise AccessError(_('This candidate is on a role you are not part of.'))
        result = super().get_candidate(applicant_id)
        result['duplicate'] = None
        if not roles or app.pb_anonymised_on or not app.pb_requisition_id:
            return result
        group = self._person_groups([app.id], roles)[app.id]
        if not group:
            return result
        ordered = app.browse(sorted(group)).sorted(lambda a: (a.create_date, a.id))
        available = ordered.filtered(lambda a: not a.pb_merged_into_id)
        possible = self._person_suggestions(app, roles, group)
        previous = app.pb_same_person_id or app.pb_possible_duplicate_id
        if previous and (previous in available or previous in possible):
            result['duplicate'] = dict(self._person_row(previous), same=bool(app.pb_same_person_id))
        rows = [self._person_row(a) for a in ordered]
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
            'again': _('Applied again on %s', format_date(self.env, again[-1].create_date.date(),
                                                         date_format='d MMM')) if repeat else '',
            'agencies': [s.vendor_id.name for s in app.pb_agency_submission_ids.sorted('submitted_on')],
            'claims': [r.employee_id.name for r in app.pb_referral_ids.sorted('submitted_on')],
        }
        if app.pb_merged_into_id:
            result.update(merged=True, can_move=False, can_recruit=False, family='closed',
                          next={'text': _('Merged')}, share=None, notes=None)
            if app.pb_merged_into_id.id in group:
                result['reason'] = _('Merged into %s', app.pb_merged_into_id.partner_name or _('Candidate'))
            else:
                result['reason'] = _('Merged')
        return result
