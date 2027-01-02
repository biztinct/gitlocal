"""Reversible hiring merges. Only the server builds or replays the journal."""
from datetime import date, timedelta

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.addons.biz_approval_workflow.models.engine import _OPEN_STATES

from .hiring_common import as_id
from .email_log import pending_candidate_mail

# Keep this inventory in step with the source-tree test, including optional addons.
PERSON = {'pb.hiring.note': 'applicant_id', 'ir.attachment': 'res_id'}
ROLE = {
    **dict.fromkeys(('pb.hiring.interview', 'pb.hiring.stage.log', 'pb.hiring.booking',
                     'pb.hiring.referral', 'pb.hiring.agency.submission', 'pb.hiring.board.event',
                     'pb.hiring.automation.run', 'pb.hiring.debrief.draft', 'calendar.event',
                     'survey.user_input'), 'applicant_id'),
    'mail.activity': 'res_id', 'pb.hiring.requisition': 'selected_applicant_id',
}
# Copy subscriptions for internal users only. Open approvals block a merge.
# Ratings and workflow positions/visits remain on the original document.
SPECIAL = {'mail.followers': 'res_id', 'biz.approval.request': 'res_id',
           'mail.scheduled.message': 'res_id', 'mail.message.schedule': 'mail_message_id',
           'pb.hiring.share': 'applicant_id', 'pb.hiring.offer': 'applicant_id',
           'pb.hiring.bgv': 'applicant_id'}
# Related fields follow their parent. Original forms, skills, pool, provenance,
# transient selections and messages belong to the original application.
KEEP = {
    'rating.rating': 'res_id', 'pb.workflow.record.stage': 'res_id', 'pb.workflow.stage.visit': 'res_id',
    'pb.hiring.feedback': 'applicant_id', 'pb.hiring.reschedule': 'applicant_id',
    'pb.hiring.bgv.item': 'applicant_id', 'pb.hiring.docreq': 'applicant_id',
    'pb.joining': 'applicant_id', 'pb.hiring.prejoin': 'applicant_id',
    'pb.hiring.cv.review': 'applicant_id', 'hr.applicant.skill': 'applicant_id',
    'hr.applicant': 'pool_applicant_id pb_origin_applicant_id pb_same_person_id '
                    'pb_possible_duplicate_id pb_merged_into_id pb_different_ids pb_confirmed_ids',
    'hr.talent.pool': 'talent_ids', 'hr.job': 'application_ids',
    'hr.employee': 'applicant_ids', 'res.partner': 'applicant_ids',
    'pb.hiring.requisition': 'applicant_ids', 'survey.invite': 'applicant_id',
    'applicant.get.refuse.reason': 'applicant_ids duplicate_applicant_ids',
    'job.add.applicants': 'applicant_ids', 'talent.pool.add.applicants': 'applicant_ids',
    'applicant.send.mail': 'applicant_ids', 'mail.mail': 'res_id', 'mail.message': 'res_id',
}


def _value(row, key):
    value = row[key]
    field = row._fields[key]
    if field.type == 'many2one':
        return value.id or False
    if field.type == 'date':
        return fields.Date.to_string(value) if value else False
    if field.type == 'datetime':
        return fields.Datetime.to_string(value) if value else False
    return value


def _change(row, values):
    """Reassignment is not a new booking, CV upload, calendar edit or mail.
    Use the base ORM so related fields are recomputed without those hooks."""
    if row._name == 'hr.applicant':
        values = dict(values)
        # Stock inverses rewrite a shared address-book contact and pool.
        # Change only these stored application columns and their dependants.
        contact = {k: values.pop(k) for k in ('partner_phone', 'email_from', 'linkedin_profile') if k in values}
        if contact:
            row.flush_recordset(list(contact))
            row._write(contact)
            row.invalidate_recordset(list(contact), flush=False)
            row.modified(list(contact))
        if values:
            row.write(values)
    else:
        models.Model.write(row, values)


def _save(log, row, values):
    old = {k: _value(row, k) for k in values if _value(row, k) != values[k]}
    if not old:
        return
    _change(row, {k: values[k] for k in old})
    log['changes'].append([row._name, row.id, old, {k: _value(row, k) for k in old}])


class HiringMerge(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _merge_details(self, keep, apps, choices):
        values = {a.id: self._person_values(a) for a in apps}
        updates = {}
        answers = dict(keep.pb_form_answers) if isinstance(keep.pb_form_answers, dict) else {}
        for key in values[keep.id]:
            sources = [a for a in apps if values[a.id][key]]
            if not sources:
                continue
            if len({values[a.id][key] for a in sources}) > 1:
                sources = [a for a in sources if a.id == as_id(choices.get(key))]
                if not sources:
                    raise UserError(_('Choose which details to keep.'))
            src = sources[0]
            if src == keep:
                continue
            if key == 'pay':
                updates['salary_expected'] = src.salary_expected
                question = keep.pb_form_id.field_ids.filtered(lambda f: f.kind == 'expected_pay')[:1]
                if question:
                    answers[question.key] = {'amount': src.salary_expected, 'currency': self._pb_expected_currency(src)}
            elif key == 'notice':
                answers['q_notice'] = src.pb_form_answers['q_notice']
            elif key == 'location':
                updates['pb_location'] = src.pb_location
                if src.pb_country_id:
                    updates['pb_country_id'] = src.pb_country_id.id
            elif key == 'linkedin':
                updates.update(pb_linkedin=values[src.id][key], linkedin_profile=values[src.id][key])
            else:
                updates['partner_phone' if key == 'phone' else 'pb_portfolio'] = values[src.id][key]
        if answers != (keep.pb_form_answers or {}):
            updates['pb_form_answers'] = answers
        for key in ('partner_name', 'email_from', 'pb_nationality', 'pb_country_id'):
            if not keep[key] and key not in updates:
                source = next((a for a in apps if a[key]), None)
                if source:
                    updates[key] = _value(source, key)
        agreed = apps.filtered('pb_consent_on').sorted('pb_consent_on')
        if agreed and (not keep.pb_consent_on or agreed[-1].pb_consent_on > keep.pb_consent_on):
            latest = agreed[-1]
            updates.update(pb_consent_on=fields.Datetime.to_string(latest.pb_consent_on),
                           pb_consent_text=latest.pb_consent_text, pb_lang=latest.pb_lang)
        return updates

    def _merge_check(self, keep, apps, roles, acknowledged, names):
        others = apps - keep
        named = keep if keep.pb_name_key else apps.filtered('pb_name_key').sorted('id')[:1]
        for app in apps:
            title = '%s (#%s)' % (app.pb_requisition_id.title, app.id)
            if app.company_id != keep.company_id:
                raise UserError(_('%s belongs to another company.', title))
            if app.pb_anonymised_on:
                raise UserError(_('%s has been erased.', title))
            if app.pb_merged_into_id or (app != keep and app.pb_merge_history):
                raise UserError(_('%s has already been merged.', title))
            if app == keep:
                continue
            if app.employee_id or app.date_closed or app.stage_id.hired_stage or app.stage_id.pb_key == 'joined' \
                    or app.stage_id.pb_family == 'done':
                raise UserError(_('%s is for someone who was hired.', title))
            if app.pb_requisition_id != keep.pb_requisition_id:
                future = self._future_interview(app)
                if future:
                    raise UserError(future)
                if self._person_row(app)['contact'] and app.id not in acknowledged:
                    raise UserError(_('Confirm that you want to close %s after an interview.', title))
            if (named and app.pb_name_key and named.pb_name_key != app.pb_name_key
                    and app.id not in names):
                raise UserError(_('Confirm that %(first)s and %(second)s are the same person.',
                                  first=named.partner_name, second=app.partner_name))
        # sudo: only unresolved requests on the checked applications can block this action.
        approval = self.env['biz.approval.request'].sudo().search([
            ('res_model', '=', 'hr.applicant'), ('res_id', 'in', others.ids),
            ('state', 'in', _OPEN_STATES)], limit=1)
        if approval:
            blocked = others.browse(approval.res_id)
            raise UserError(_('Finish or withdraw the approval for %(role)s (#%(number)s) before merging.',
                              role=blocked.pb_requisition_id.title, number=blocked.id))
        for model in ('pb.hiring.offer', 'pb.hiring.bgv'):
            # sudo: check even inactive offers and checks on the selected applications.
            blocked = self.env[model].sudo().with_context(active_test=False).search(
                [('applicant_id', 'in', others.ids)], limit=1)
            if blocked:
                app = blocked.applicant_id
                title = '%s (#%s)' % (app.pb_requisition_id.title, app.id)
                raise UserError(_('%s has an offer.', title) if model == 'pb.hiring.offer'
                                else _('%s has a background check.', title))
        if any(a.pb_different_ids & apps for a in apps) or not set(others.ids) <= self._person_groups(
                keep.ids, roles)[keep.id]:
            raise UserError(_('Link these applications as the same person first.'))

    def _merge_shares(self, log, keep, same):
        shares = (keep | same).pb_share_ids.sorted('id')
        by_reader = {s.user_id.id: s for s in shares if s.applicant_id == keep}
        for share in shares:
            if share.applicant_id == keep:
                continue
            target = by_reader.get(share.user_id.id)
            if not target:
                _save(log, share, {'applicant_id': keep.id})
                by_reader[share.user_id.id] = share
            elif share.active:
                parts = share._part_set() | (target._part_set() if target.active else set())
                _save(log, target, {'active': True, 'parts': ','.join(sorted(parts))})
                _save(log, share, {'active': False})

    def _merge_claims(self, log, keep, same):
        applications = keep | same
        claims = applications.pb_referral_ids.sorted(lambda r: (r.submitted_on or r.create_date, r.id))
        first = claims.filtered('credit')[:1]
        for claim in claims - first:
            _save(log, claim, {'credit': False, 'is_later_claim': True})
        submissions = applications.pb_agency_submission_ids.filtered(
            lambda s: s.state == 'accepted').sorted(lambda s: (s.submitted_on, s.id))
        owner = submissions[:1].vendor_id or applications.filtered('pb_agency_vendor_id').sorted(
            lambda a: (a.create_date, a.id))[:1].pb_agency_vendor_id
        if owner:
            _save(log, keep, {'pb_agency_vendor_id': owner.id})

    def _can_follow_kept(self, keep, user):
        if not user.active or user.share or keep.company_id not in user.company_ids:
            return False
        # Check before subscribing. A subscription itself can grant record access.
        reader = self.with_user(user).with_context(allowed_company_ids=[keep.company_id.id])
        return (keep.with_env(reader.env).has_access('read')
                and keep.pb_requisition_id in reader._person_roles(keep.pb_requisition_id.id))

    def _merge_pools(self, applications, company):
        pools = applications.talent_pool_ids | applications.pool_applicant_id.talent_pool_ids
        return pools.filtered(lambda pool: not pool.company_id or pool.company_id == company)

    def _merge_additions(self, log, keep, others):
        """Copy only missing memberships, skill levels and internal followers.
        The original skill history, CV reviews and star rating never move.
        """
        log['memberships'] = {}
        for field in ('talent_pool_ids', 'categ_ids', 'pb_cv_skill_ids'):
            incoming = others[field]
            if field == 'talent_pool_ids':
                incoming = self._merge_pools(others, keep.company_id)
            missing = incoming - keep[field]
            if missing:
                log['memberships'][field] = missing.ids
                keep.write({field: [fields.Command.link(key) for key in missing.ids]})
        if any(a.pb_screen == 'future_fit' or a.pb_bank_from_merge for a in others):
            _save(log, keep, {'pb_bank_from_merge': True})
        have = set(keep.applicant_skill_ids.skill_id.ids)
        log['skills'] = []
        for skill in others.applicant_skill_ids.sorted(
                lambda s: (s.valid_to or date.max, s.valid_from or s.create_date.date(), s.id),
                reverse=True):
            if skill.skill_id.id in have:
                continue
            have.add(skill.skill_id.id)
            # Computed, editable skill fields need explicit values on a copy.
            added = skill.copy({'applicant_id': keep.id, 'skill_id': skill.skill_id.id,
                                'skill_level_id': skill.skill_level_id.id, 'skill_type_id': skill.skill_type_id.id,
                                'valid_from': skill.valid_from, 'valid_to': skill.valid_to})
            log['skills'].append([added.id, {k: _value(added, k) for k in
                ('skill_id', 'skill_type_id', 'skill_level_id', 'valid_from', 'valid_to')}])
        log['followers'] = []
        # sudo: copy only active, internal subscriptions on these applications.
        followers = self.env['mail.followers'].sudo()
        existing = set(keep.message_follower_ids.partner_id.ids)
        for follower in others.message_follower_ids:
            partner = follower.partner_id
            if partner.id in existing or not partner.active or not any(
                    self._can_follow_kept(keep, u) for u in partner.user_ids):
                continue
            existing.add(partner.id)
            added = followers.create({'res_model': 'hr.applicant', 'res_id': keep.id,
                                      'partner_id': partner.id,
                                      'subtype_ids': [fields.Command.set(follower.subtype_ids.ids)]})
            log['followers'].append([added.id, partner.id, sorted(added.subtype_ids.ids)])

    def _undo_additions(self, log, keep):
        for field, keys in log.get('memberships', {}).items():
            if field in ('talent_pool_ids', 'categ_ids', 'pb_cv_skill_ids'):
                remove = set(keep[field].ids).intersection(keys)
                if remove:
                    keep.write({field: [fields.Command.unlink(key) for key in remove]})
        for key, snapshot in log.get('skills', []):
            skill = keep.applicant_skill_ids.filtered(lambda s: s.id == key)
            if skill and all(_value(skill, k) == v for k, v in snapshot.items()):
                skill.unlink()
        for key, partner, subtypes in log.get('followers', []):
            row = keep.message_follower_ids.filtered(lambda f: f.id == key)
            if row and row.partner_id.id == partner and sorted(row.subtype_ids.ids) == subtypes:
                row.unlink()

    def _stop_merge_mail(self, log, others):
        # Stopped sends are evidence, never an undo instruction. A scheduled
        # post has no queued mail yet, so keep a cancelled log entry for it.
        stopped = log['stopped'] = []
        for app, item, address in pending_candidate_mail(self.env, others):
            if item._name == 'mail.mail':
                item.write({'state': 'cancel', 'pb_merge_stopped': True})
                mail = item
            else:
                message = item.mail_message_id if item._name == 'mail.message.schedule' else item
                # sudo: create only a stopped history entry for the checked recipient.
                mail = self.env['mail.mail'].sudo().create({
                    'model': 'hr.applicant', 'res_id': app.id, 'email_to': address,
                    'state': 'cancel', 'auto_delete': False, 'pb_merge_stopped': True,
                    'subject': message.subject or _('Scheduled message'), 'body_html': message.body or ''})
                item.unlink()
            stopped.append([item._name, item.id, mail.id])

    def _merge_related(self, log, keep, others):
        same = others.filtered(lambda a: a.pb_requisition_id == keep.pb_requisition_id)
        if same:
            self._merge_shares(log, keep, same)
            self._merge_claims(log, keep, same)
        # sudo: only pointers to checked applications, never arbitrary models
        # or IDs from the client. Include inactive shares, files and activities.
        for model, pointer in {**PERSON, **ROLE}.items():
            if model not in self.env or pointer not in self.env[model]._fields:
                continue
            source = others if model in PERSON or model in ('mail.activity', 'pb.hiring.requisition') else same
            if not source:
                continue
            domain = [(pointer, 'in', source.ids)]
            if pointer == 'res_id':
                domain.append(('res_model', '=', 'hr.applicant'))
            if model == 'pb.hiring.requisition':
                domain.append(('id', 'in', source.pb_requisition_id.ids))
            for row in self.env[model].sudo().with_context(active_test=False).search(domain):
                old = _value(row, pointer)
                values = {pointer: keep.id}
                if model == 'ir.attachment':
                    if old not in same.ids:
                        # A panellist may still read only this original file,
                        # never a replacement or another role's documents.
                        log.setdefault('panel_files', {})[str(row.id)] = [old, row.checksum, row.name, row.pb_form_key]
                    # Never restore a revoked bearer token on undo.
                    if row.access_token:
                        row.write({'access_token': False})
                elif model == 'mail.activity' and old not in same.ids:
                    values = {'active': False}
                elif model == 'pb.hiring.requisition' and old not in same.ids:
                    values = {pointer: False}
                elif (model in ('pb.hiring.automation.run', 'calendar.event')
                      and row.res_model == 'hr.applicant' and row.res_id == old):
                    values['res_id'] = keep.id
                _save(log, row, values)

    def _act_merge_applications(self, payload):
        roles = self._person_edit_roles()
        selected = payload.get('ids')
        acknowledged = payload.get('acknowledged', [])
        names = payload.get('names', [])
        if not isinstance(names, list):
            names = []
        choices = payload.get('choices', {})
        if not isinstance(selected, list) or not isinstance(acknowledged, list) or not isinstance(choices, dict):
            raise UserError(_('Choose 2 to 25 different applications.'))
        ids = [as_id(payload.get('keep'))] + [as_id(i) for i in selected]
        if not 2 <= len(ids) <= 25 or not all(ids) or len(set(ids)) != len(ids):
            raise UserError(_('Choose 2 to 25 different applications.'))
        apps = self._person_apps(ids, roles)
        apps._pb_lock_people()
        keep, others = apps[:1], apps[1:]
        self._merge_check(keep, apps, roles, acknowledged, names)
        updates = self._merge_details(keep, apps, choices)
        log = {'ids': ids, 'by': self.env.uid, 'at': fields.Datetime.to_string(fields.Datetime.now()),
               'changes': [], 'roles': [a.pb_requisition_id.id for a in apps]}
        self._stop_merge_mail(log, others)
        self._merge_additions(log, keep, others)
        # sudo: a single upper bound on existing mail, never its contents.
        # An interview reassignment must not change who a past email was for.
        log['last_mail'] = self.env['mail.mail'].sudo().search([], order='id desc', limit=1).id or 0
        self._merge_related(log, keep, others)
        if 'email_from' in updates and log['last_mail']:
            # No address on the kept application means no earlier mail on
            # it can be attributed to the newly filled address.
            history = dict(keep.pb_mail_history or {})
            history['addresses'] = [*history.get('addresses', []), [log['last_mail'], False]]
            updates['pb_mail_history'] = history
        _save(log, keep, updates)
        for app in others:
            _save(log, app, {'active': False, 'pb_merged_into_id': keep.id,
                             'pb_merged_elsewhere': app.pb_requisition_id != keep.pb_requisition_id})
        keep.write({'pb_merge_history': [*(keep.pb_merge_history or []), log]})
        keep._message_log(message_type='comment', body=_(
            'Applications merged. You can read the earlier applications under Applications.'))
        count = len(log['stopped'])
        moved = [change[0] for change in log['changes']]
        note = _('Applications merged. Notes (%(notes)s) · Files (%(files)s) · Tags (%(tags)s) · Pools (%(pools)s) · Emails stopped (%(stopped)s)',
                 notes=moved.count('pb.hiring.note'), files=moved.count('ir.attachment'),
                 tags=len(log['memberships'].get('categ_ids', [])),
                 pools=len(log['memberships'].get('talent_pool_ids', [])), stopped=count)
        return {'id': keep.id, 'note': note, 'stopped': count}

    def _act_take_apart(self, payload):
        self._require_write()
        roles = self._person_roles()
        keep = self._person_apps([as_id(payload.get('keep'))], roles)
        history = keep.pb_merge_history
        if not history:
            raise UserError(_('There is nothing to take apart.'))
        if fields.Datetime.now() > (
                fields.Datetime.to_datetime(history[-1]['at']) + timedelta(days=30)):
            raise UserError(_('You can only take applications apart within 30 days.'))
        log = history[-1]
        apps = self._person_apps(log['ids'], roles)
        apps._pb_lock_people()
        if keep.pb_merge_history != history or [a.pb_requisition_id.id for a in apps] != log['roles'] \
                or any(a.pb_merged_into_id != keep or a.pb_anonymised_on for a in apps[1:]):
            raise UserError(_('Someone else changed these applications. Open them again.'))
        self._undo_additions(log, keep)
        for model, key, old, after in reversed(log['changes']):
            # sudo: trusted private journal only. Deleted or reassigned rows
            # and details edited since the merge are left alone.
            if model not in self.env or model not in {*PERSON, *ROLE, 'pb.hiring.share', 'hr.applicant'}:
                continue
            row = self.env[model].sudo().with_context(active_test=False, tracking_disable=True,
                                                     pb_no_automation=True).browse(key).exists()
            if not row:
                continue
            if model in ('ir.attachment', 'mail.activity') and row.res_model != 'hr.applicant':
                continue
            if model == 'ir.attachment' and row.res_id == keep.id and row.access_token:
                row.write({'access_token': False})
            if model == 'hr.applicant' and key == keep.id:
                # A later edit to one detail does not cancel other restorations.
                restore = {k: v for k, v in old.items() if _value(row, k) == after[k]}
                if 'pb_form_answers' in old and 'pb_form_answers' not in restore:
                    # Restore just the merged answers. Keep anything added or
                    # edited on the form in the meantime.
                    original = old['pb_form_answers'] or {}
                    current = dict(row.pb_form_answers or {})
                    for name, value in after['pb_form_answers'].items():
                        if original.get(name) != value and current.get(name) == value:
                            if name in original:
                                current[name] = original[name]
                            else:
                                current.pop(name, None)
                    if current != (row.pb_form_answers or {}):
                        restore['pb_form_answers'] = current
                if restore:
                    _change(row, restore)
            elif all(_value(row, k) == v for k, v in after.items()):
                _change(row, old)
        keep.write({'pb_merge_history': history[:-1] or False})
        keep._message_log(message_type='comment', body=_('Applications taken apart.'))
        return {'id': keep.id, 'note': _('Applications taken apart.')}
