"""Start pack. Identity comes from the logged-in user, never an incoming plan or company."""
from datetime import date
import json

from psycopg2 import OperationalError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import file_open, format_datetime

from ..credentials import check_credentials
from . import start_files
from .pay_reader import oversized_pay_file
from .approval_page import routes
from .start_changes import StartError, apply_people, optional_step, undo_people
from .start_people import MODELS, PeoplePlan, lookalikes
from .start_fill import FillProblems, centre_problems, fill_answers, withdraw_answers


# The ordinary attachment indexer extracts text even from PDFs and spreadsheets.
# An in-process marker cannot be supplied through an RPC context.
_KEEP_ONLY = object()


class PrivatePayFile(models.Model):
    _inherit = 'ir.attachment'

    @api.model
    def _index(self, bin_data, mimetype, checksum=None):
        if self.env.context.get('_cs_keep_only') is _KEEP_ONLY:
            return None
        return super()._index(bin_data, mimetype, checksum=checksum)


def _when(env, value):
    return format_datetime(env, value, dt_format='d MMM y, h:mm a').replace(' AM', ' am').replace(' PM', ' pm')


class SetupUpload(models.Model):
    _name = 'pb.cs.upload'
    _description = 'Start pack file'
    _order = 'id desc'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([('people', 'People file'), ('calendar', 'Calendar and shifts'),
                             ('pay', 'Past pay months')], required=True)
    attachment_id = fields.Many2one('ir.attachment', ondelete='restrict')
    name = fields.Char(required=True)
    state = fields.Selection([('read', 'Ready to confirm'), ('problems', 'Needs fixing'), ('confirmed', 'Confirmed'),
                              ('applied', 'Applied'), ('kept', 'Saved'), ('removed', 'Removed')], required=True)
    uploaded_by = fields.Many2one('res.users', required=True, ondelete='restrict')
    columns = fields.Json()
    column_order = fields.Json()  # JSONB objects do not preserve sheet order.
    rows = fields.Json()
    summary = fields.Json()
    problems = fields.Json()
    confirmed_by = fields.Many2one('res.users', ondelete='restrict')
    confirmed_at = fields.Datetime()
    removed_by = fields.Many2one('res.users', ondelete='restrict')
    removed_at = fields.Datetime()
    created = fields.Json()
    current = fields.Boolean(default=True, index=True)
    revision = fields.Integer(default=1)
    remove_ids = fields.Json()
    removals_saved = fields.Boolean(default=False)
    merged = fields.Json()
    read_lang = fields.Char()
    pay_month = fields.Date()
    _month_start = models.Constraint(
        "CHECK (pay_month IS NULL OR (kind = 'pay' AND EXTRACT(DAY FROM pay_month) = 1))",
        'Choose the first day of the pay month.')
    _one_month = models.UniqueIndex("(plan_id, pay_month) WHERE current AND kind = 'pay'")
    _one_current = models.UniqueIndex("(plan_id, kind) WHERE current AND kind != 'pay'")

    def _month_has_choices(self):
        self.ensure_one()
        reading = self.env['pb.cs.pay.read'].sudo().search([('upload_id', '=', self.id)])
        return bool(reading.confirmed_by or reading.decisions)

    def _pay_note_count(self):
        self.ensure_one()
        run = self.env['pb.cs.pay.replay'].sudo().search([('plan_id', '=', self.plan_id.id)])
        if not run or not any(v[0] == self.id for v in run.draft_id.sources or []):
            return 0
        return sum(len(l.notes or {}) or 1 for l in run.line_ids.filtered('note')) + sum(
            len(v['notes']) for v in (run.carried or {}).values())

    def _in_pay_draft(self):
        self.ensure_one()
        drafts = self.env['pb.cs.pay.draft'].sudo().search([('plan_id', '=', self.plan_id.id)])
        return any(v[0] == self.id for draft in drafts for v in draft.sources or [])

    def _drop_readings(self):
        # Include previous drafts kept after a reviewer's explicit copy.
        uploads = self.sudo().filtered(lambda u: u.kind == 'pay')
        if uploads:
            ids = set(uploads.ids)
            drafts = uploads.env['pb.cs.pay.draft'].search([('plan_id', 'in', uploads.plan_id.ids)])
            removed = drafts.filtered(lambda d: any(v[0] in ids for v in d.sources or []))
            for plan in uploads.plan_id:
                if plan.pay_draft_id and plan.pay_draft_id in removed:
                    plan.pay_draft_id = (drafts - removed).filtered(lambda d: d.plan_id == plan).sorted('id')[-1:]
            removed.unlink()
            for plan in uploads.plan_id:
                for upload in uploads.filtered(lambda u: u.plan_id == plan):
                    withdraw_answers(plan, upload, unchecked_only=True)
            uploads.env['pb.cs.pay.read'].search([('upload_id', 'in', uploads.ids)]).unlink()

    def unlink(self):
        self.check_access('unlink')
        self._drop_readings()
        originals = self.env['ir.attachment'].sudo()
        for upload in self.sudo().filtered(lambda u: u.kind == 'pay' and u.attachment_id):
            originals |= upload._attachment()
        result = super().unlink()
        originals.exists().unlink()
        return result

    def _can_download_start(self):
        if self.kind != 'pay':
            return True
        # Before assigning a month the sender can still check their own upload.
        return not self.plan_id._is_live() and (self.plan_id._can_review_pay() or (
            self.env.user.share and self.current and not self.pay_month and self.uploaded_by.id == self.env.uid))

    def _start_status(self):
        self.ensure_one()
        if self.kind == 'pay' and self.current and self.pay_month and not self.plan_id._is_live():
            return self.env['pb.cs.pay.read'].search([('upload_id', '=', self.id)])._status()
        if self.state == 'removed' and not self.confirmed_by and self.kind != 'pay':
            return self.env._('Replaced')
        if self.kind == 'calendar' and self.state == 'read':
            return self.env._('Read · answers filled for you to check')
        return dict(self._fields['state']._description_selection(self.env))[self.state]

    def _ordered_columns(self):
        self.ensure_one()
        if self.kind != 'people':
            return []
        if self.column_order:
            return self.column_order
        # Files read before column_order was added still have their original workbook.
        columns, _, _ = start_files.people(self.with_context(lang=self.read_lang or 'en_US').env,
                                           self._attachment().raw, self.columns)
        return list(columns)

    def _attachment(self):
        self.ensure_one()
        file = self.attachment_id
        if (not file or file.res_model != self._name or file.res_id != self.id or file.public
                or file.company_id != self.plan_id.company_id):
            raise AccessError(self.env._('This file is not available.'))
        return file


class SetupSource(models.Model):
    _inherit = 'pb.cs.source'

    start_pack = fields.Boolean(string='Start pack')


class StartPack(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _start_scope(self, *, changing=False, download=False):
        plan, person = self._answer_actor()
        company = plan.company_id
        # Drop caller-provided defaults and flags before performing even a scoped write.
        plan = plan.with_context({}, allowed_company_ids=[company.id], lang=self.env.lang,
            tracking_disable=True, mail_notrack=True, mail_create_nosubscribe=True,
            mail_create_nolog=True, mail_auto_subscribe_no_notify=True, mail_notify_force_send=False,
            mail_post_autofollow=False, no_reset_password=True).with_company(company)
        if plan._is_live() and (not download or person or changing):
            raise UserError(self.env._('This company is already live. Start pack is closed.'))
        if changing:
            plan._lock_for_change()
        return plan, person

    def _start_domain(self, person):
        self.ensure_one()
        domain = [('plan_id', '=', self.id)]
        if person and person != self.main_contact_id:
            domain.append(('uploaded_by', '=', person.user_id.id))
        return domain

    def _start_item(self, person, item, revision=None):
        if type(item) is not int or item <= 0:
            raise AccessError(self.env._('This file is not available.'))
        upload = self.env['pb.cs.upload'].search(self._start_domain(person) + [('id', '=', item)])
        if not upload:
            raise AccessError(self.env._('This file is not available.'))
        if revision is not None and (type(revision) is not int or revision != upload.revision or not upload.current):
            raise UserError(self.env._('This file changed. Open Start pack again.'))
        return upload

    def _has_start_files(self):
        return bool(self.env['pb.cs.upload'].sudo().search_count([('plan_id', '=', self.id),
            ('current', '=', True)], limit=1) or self.env['pb.cs.source'].sudo().search_count([
                ('plan_id', '=', self.id), ('start_pack', '=', True)], limit=1))

    @api.model
    def _start_template(self, kind):
        plan, _person = self._start_scope()
        values, holidays = {}, []
        if kind == 'people':
            for key in ('department', 'job', 'level', 'workplace', 'code'):
                model = MODELS[key]
                if model in plan.env:
                    companies = [plan.company_id.id, False] if key == 'level' else [plan.company_id.id]
                    rows = plan.env[model].search([('company_id', 'in', companies)])
                    values[key] = sorted(set(rows.mapped('code' if key == 'code' else 'name')))
                    if key == 'code':
                        values['centre'] = sorted(set(rows.mapped('name')))
            values['parent'] = values.get('department', [])
        elif kind == 'calendar':
            with file_open('pb_timeoff/data/standard_days.json', 'r') as f:
                standard = json.load(f).get(plan.company_id.country_id.code, {})
            year = fields.Date.context_today(plan).year
            holidays = [(date.fromisoformat(day), name) for y in (year, year + 1)
                        for day, name in sorted(standard.get(str(y), {}).items())]
        else:
            raise UserError(self.env._('Choose the people or calendar template.'))
        return start_files.template(plan.env, kind, values, holidays)

    def _start_read(self, kind, data, mapping=None, merged=()):
        preview = None
        if kind == 'people':
            columns, rows, problems = start_files.people(self.env, data, mapping)
            for pair in merged:
                for row in rows:
                    for key in (('department', 'parent') if pair['key'] == 'department' else ('job',)):
                        if row.get(key) == pair['old']:
                            row[key] = pair['new']
            preview = PeoplePlan(self, rows)
            summary = dict(preview.summary, offers=lookalikes(rows))
            problems.extend(preview.problems)
            if not problems:
                problems.extend(centre_problems(self, preview))
            rows = preview.rows
        else:
            columns, rows, problems = start_files.calendar(self.env, data)
            summary = dict(days=len(rows['days']), shifts=len(rows['shifts']),
                           incomplete=sum(1 for r in rows['shifts'] if not {'start', 'end', 'break'} <= r.keys()))
        return dict(columns=columns, column_order=list(columns), read_lang=self.env.lang, merged=list(merged), rows=rows, summary=summary, problems=problems,
                    state='problems' if problems else 'read'), preview

    @api.model
    def _start_upload(self, kind, filename, data):
        plan, person = self._start_scope(changing=kind != 'pay')
        if kind not in ('people', 'calendar', 'pay', 'handbook'):
            raise UserError(self.env._('Choose a file type.'))
        if not isinstance(filename, str) or not isinstance(data, bytes):
            raise UserError(self.env._('Choose a file first.'))
        name = filename.replace('\\', '/').split('/')[-1].strip()
        check_credentials(self.env, name)
        if not name or len(name) > 240 or any(ord(c) < 32 for c in name):
            raise UserError(self.env._('Give the file a name and try again.'))
        if not data or len(data) > start_files.MAX_SIZE:
            raise UserError(self.env._('Choose a file with some content, up to 10 MB.'))
        if kind == 'pay':
            if oversized_pay_file(data, name):
                raise UserError(self.env._('Use no more than 5,000 people on each sheet.'))
            plan._lock_for_change()
        if kind == 'handbook':
            source = self._collect('files', upload=(name, data))
            source.start_pack = True
            return source
        files = plan.env['pb.cs.upload']
        previous = files.search([('plan_id', '=', plan.id), ('kind', '=', kind), ('current', '=', True)])
        ext = name.lower().rsplit('.', 1)[-1]
        preview = None
        if kind == 'pay':
            if len(previous) >= 6:
                raise UserError(self.env._('Keep up to six pay files. Remove one before adding another.'))
            try:
                if ext not in ('pdf', 'xls', 'xlsx', 'csv'):
                    raise UserError('')
                mime = 'text/csv' if ext == 'csv' else plan._file_type(name, data, False)
            except UserError:
                if ext in ('xlsx', 'xls', 'csv'):
                    raise UserError(self.env._('We could not open this file. Save it again as Excel (.xlsx) or CSV and upload it again.')) from None
                raise UserError(self.env._('Choose an Excel or CSV file. We keep PDF files but cannot read them.')) from None
            values = dict(state='kept')
        else:
            if ext != 'xlsx':
                raise UserError(self.env._('Choose a readable Excel file saved as .xlsx.'))
            mime = plan._file_type(name, data, False)
            values, preview = plan._start_read(kind, data)
        with self.env.cr.savepoint():
            if previous and kind != 'pay':
                previous.write(dict(current=False, **({} if previous.confirmed_by else {'state': 'removed'})))
                previous.flush_recordset(['current'])
            upload = files.create(dict(values, plan_id=plan.id, kind=kind, name=name, uploaded_by=self.env.uid))
            attachments = plan.env['ir.attachment']
            if kind == 'pay':
                attachments = attachments.with_context(_cs_keep_only=_KEEP_ONLY)
            upload.attachment_id = attachments.create(dict(name=name, raw=data, mimetype=mime,
                res_model=upload._name, res_id=upload.id, company_id=plan.company_id.id, public=False))
            fill_answers(plan, person, upload, preview)
        return upload

    @api.model
    def _start_rematch(self, item, revision, mapping, merge=()):
        plan, person = self._start_scope(changing=True)
        upload = plan._start_item(person, item, revision)
        if upload.kind != 'people' or upload.state not in ('read', 'problems'):
            raise UserError(self.env._('This file changed. Open Start pack again.'))
        if merge and mapping != upload.columns:
            raise UserError(self.env._('Save the column matches before merging names.'))
        offers = upload.summary.get('offers', [])
        if any(type(i) is not int or not 0 <= i < len(offers) for i in merge):
            raise UserError(self.env._('Check the suggested names again.'))
        merged = list(upload.merged or []) if mapping == upload.columns else []
        merged.extend(offers[i] for i in merge)
        values, preview = plan._start_read('people', upload._attachment().raw, mapping, merged)
        eligible = {d['id'] for d in values['summary']['extra'] if d['removable']}
        upload.write(dict(values, revision=revision + 1,
                          remove_ids=sorted(eligible.intersection(upload.remove_ids or []))))
        fill_answers(plan, person, upload, preview)
        return upload

    @api.model
    def _start_removals(self, item, revision, selected):
        plan, person = self._start_scope(changing=True)
        upload = plan._start_item(person, item, revision)
        if person and person != plan.main_contact_id:
            raise AccessError(self.env._('Ask the main contact or administrator to confirm this file.'))
        if upload.kind != 'people' or upload.state != 'read':
            raise UserError(self.env._('Check the file before confirming it.'))
        allowed = {d['id'] for d in upload.summary['extra'] if d.get('removable')}
        if not set(selected) <= allowed:
            raise UserError(self.env._('Check the departments again.'))
        upload.write(dict(remove_ids=sorted(set(selected)), removals_saved=True))

    def _refresh_pending_people(self):
        pending = self.env['pb.cs.upload'].search([('plan_id', '=', self.id), ('kind', '=', 'people'),
            ('current', '=', True), ('state', 'in', ('read', 'problems'))])
        if not pending:
            return
        reader = self.with_context(lang=pending.read_lang or 'en_US')
        values, preview = reader._start_read('people', pending._attachment().raw, pending.columns, pending.merged or [])
        eligible = {d['id'] for d in preview.summary['extra'] if d['removable']}
        pending.write(dict(values, revision=pending.revision + 1,
                           remove_ids=sorted(eligible.intersection(pending.remove_ids or []))))
        # Rebuild unchecked groups from the surviving departments even in topics now hidden.
        contact = self.contact_ids.filtered(lambda c: c.user_id == pending.uploaded_by)[:1]
        fill_answers(reader, contact, pending, preview, refreshing=True)
        if pending.state == 'problems':
            withdraw_answers(self, pending, unchecked_only=True)

    @api.model
    def start_pack_action(self, item, revision, action):
        """Only the upload identity and action cross the public write boundary."""
        plan, person = self._start_scope(changing=True)
        undo = action == 'undo'
        if undo and not self._can_manage_plan():
            raise AccessError(self.env._('Only a set-up manager or administrator can remove these records.'))
        if person and person != plan.main_contact_id and action != 'remove_pay':
            raise AccessError(self.env._('Ask the main contact or administrator to confirm this file.'))
        upload = plan._start_item(person, item)
        if (type(revision) is not int or upload.revision != revision or not undo and not upload.current):
            raise UserError(self.env._('This file changed. Open Start pack again.'))
        if action == 'remove_pay' and upload.kind == 'pay' and upload.state == 'kept':
            original = upload._attachment()
            upload._drop_readings()
            upload.write(dict(attachment_id=False, state='removed', current=False, revision=revision + 1))
            original.unlink()
            plan._fill_pay()
            return True
        if upload.kind != 'people' or action not in ('confirm', 'undo'):
            raise UserError(self.env._('Choose a people file.'))
        if undo:
            if upload.state != 'confirmed':
                raise UserError(self.env._('This file has already been removed.'))
            confirmed = plan.env['pb.cs.upload'].search([('plan_id', '=', plan.id),
                ('kind', '=', 'people'), ('state', '=', 'confirmed')], order='id desc', limit=2)
            if confirmed[:1] != upload:
                raise UserError(self.env._('Remove the newer file first.'))
            previous = confirmed[1:]
        elif upload.state != 'read' or upload.problems:
            raise UserError(self.env._('Check the file before confirming it.'))
        try:
            with self.env.cr.savepoint():
                if undo:
                    undo_people(plan, upload.created or {})
                    withdraw_answers(plan, upload)
                    was_current = upload.current
                    upload.write(dict(state='removed', current=False, revision=revision + 1,
                                      removed_by=self.env.uid, removed_at=fields.Datetime.now()))
                    if previous and was_current:
                        upload.flush_recordset(['current'])
                        previous.current = True
                else:
                    # Match translated job and contract names as the uploader saw them.
                    preview = PeoplePlan(plan.with_context(lang=upload.read_lang or 'en_US'), upload.rows)
                    if preview.problems:
                        raise StartError(preview.problems[0]['message'])
                    if any(upload.summary.get(k) != v for k, v in preview.summary.items()):
                        raise StartError(self.env._('The people or departments changed. Read the file again.'))
                    remove = set(upload.remove_ids or []) if upload.removals_saved else set()
                    if not remove <= {d['id'] for d in preview.summary['extra'] if d.get('removable')}:
                        raise StartError(self.env._('Check the departments again.'))
                    preview.archived_level = any(
                        job.pb_level_id and not job.pb_level_id.active
                        for token, job in preview.records.get('job', {}).items() if token in preview.links['job'])
                    changes = apply_people(preview, remove, upload.id)
                    fill_answers(plan, person, upload, preview, confirming=True)
                    upload.write(dict(confirmed_by=self.env.uid, confirmed_at=fields.Datetime.now(),
                                      state='confirmed', created=changes, revision=revision + 1))
                    plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('fill_warning', '=', True)]).write(
                        {'fill_warning': False})
        except FillProblems as exc:
            # The inner savepoint has rolled back every master-data write.
            upload.write(dict(state='problems', problems=exc.problems))
            return False
        except StartError as exc:
            raise UserError(str(exc)) from None
        except OperationalError:
            raise  # Preserve the framework's concurrency retry.
        except Exception as exc:
            if undo:
                raise UserError(self.env._('A record is still in use. Nothing was removed.')) from exc
            raise UserError(self.env._('Check the names and staff numbers. Nothing was changed.')) from exc
        if undo and previous:
            with optional_step(plan.env, previous.id, 'restore earlier answers'):
                reader = plan.with_context(lang=previous.read_lang or 'en_US')
                preview = PeoplePlan(reader, previous.rows)
                skipped = fill_answers(reader, False, previous, preview, confirming=True, restoring=True)
                if skipped:
                    upload.summary = dict(upload.summary or {}, unrestored=skipped)
        with optional_step(plan.env, upload.id, 'refresh the pending People file'):
            plan._refresh_pending_people()
        return True

    @api.model
    def _start_download(self, item, *, handbook=False):
        plan, person = self._start_scope(download=True)
        if handbook:
            source = self._source_file(item)
            if person or not source.start_pack or source.plan_id != plan:
                raise AccessError(self.env._('This file is not available.'))
            return source.attachment_id
        upload = plan._start_item(person, item)
        if (not upload.current and person) or not upload._can_download_start():
            raise AccessError(self.env._('This file is not available.'))
        return upload._attachment()

    def _removed_summary(self, created, skipped=()):
        parts = []
        for model in self._start_counts():
            n = len(created.get(model, []))
            if not n:
                continue
            if model == 'hr.employee':
                parts.append(self.env._('1 person') if n == 1 else self.env._('%(count)s people', count=n))
            elif model == 'hr.department':
                parts.append(self.env._('1 department') if n == 1 else self.env._('%(count)s departments', count=n))
            elif model == 'hr.job':
                parts.append(self.env._('1 job') if n == 1 else self.env._('%(count)s jobs', count=n))
            elif model == 'pb.job.level':
                parts.append(self.env._('1 job level') if n == 1 else self.env._('%(count)s job levels', count=n))
            elif model == 'pb.cost.centre':
                parts.append(self.env._('1 cost centre') if n == 1 else self.env._('%(count)s cost centres', count=n))
            else:
                parts.append(self.env._('1 workplace') if n == 1 else self.env._('%(count)s workplaces', count=n))
        result = (self.env._('Removed: %(items)s', items=', '.join(parts)) if parts else
                  self.env._('Confirmation undone. No new records to remove.'))
        if skipped:
            names = self.env['pb.cs.question'].browse(skipped).exists().mapped('name')
            result += ' ' + self.env._('Could not restore answers for these questions: %(questions)s',
                                       questions=' · '.join(names))
        return result

    def _start_review(self, can_undo):
        can_undo = can_undo and not self._is_live()
        files = self.env['pb.cs.upload'].search([('plan_id', '=', self.id)])
        rows = []
        newest = files.filtered(lambda f: f.state == 'confirmed' and f.kind == 'people')[:1]
        for u in files:
            counts = [self.env._('%(item)s: %(count)s', item=label, count=len(u.created.get(model, [])))
                      for model, label in self._start_counts().items() if u.created and u.created.get(model)]
            rows.append(dict(id=u.id, company_id=self.company_id.id, name=u.name, revision=u.revision, state=u.state,
                status=u._start_status(),
                by=u.confirmed_by.name or '', at=_when(self.env, u.confirmed_at),
                removed_by=u.removed_by.name or '', removed_at=_when(self.env, u.removed_at),
                result=self._removed_summary(u.created, (u.summary or {}).get('unrestored')) if u.removed_by else '',
                counts=' · '.join(counts), undo=can_undo and u == newest,
                pay_review=u.kind == 'pay' and u.current and bool(u.pay_month) and self._can_review_pay() and not self._is_live(),
                url=('/client-setup/start/file?item=%s&company=%s' % (u.id, self.company_id.id)
                     if u._can_download_start() else False)))
        for source in self.env['pb.cs.source'].search([('plan_id', '=', self.id), ('start_pack', '=', True)]):
            rows.append(dict(id='source-%s' % source.id, name=source.name, status=self.env._('Handbook and policies'),
                             url='/client-setup/start/file?item=%s&company=%s&handbook=1' % (source.id, self.company_id.id)))
        return rows

    def _start_counts(self):
        return {'hr.employee': self.env._('People'), 'hr.department': self.env._('Departments'),
                'hr.job': self.env._('Jobs'), 'pb.job.level': self.env._('Job levels'),
                'pb.cost.centre': self.env._('Cost centres'), 'hr.work.location': self.env._('Workplaces')}

    @api.model
    def _start_page(self):
        plan, person = self._start_scope()
        files = plan.env['pb.cs.upload'].search(plan._start_domain(person) + [('current', '=', True)])
        # A file can supply a prerequisite (for example, the first team).
        # Keep the denominator stable while those questions become available.
        assigned = plan._assigned_questions(person)
        later = plan._later_questions(assigned)
        questions = assigned.filtered(lambda q: q.id not in later).sorted(lambda q: q._answer_order())
        basics = questions.filtered(lambda q: q.fill_source == 'basics')
        answers = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])
        pay_fills = answers.filtered(lambda a: a.fill_upload_id.kind == 'pay').question_id
        answered = answers.filtered(lambda a: a.state == 'answered' and not a._start_unchecked()).question_id
        paths = routes(questions)
        pending_table = bool(paths) and not plan._routes_done(paths, {a.question_id.id: a for a in answers})
        people = files.filtered(lambda u: u.kind == 'people')
        # A replaced file is history, not a second download or confirmation.
        replaced = {}
        for current in files.filtered(lambda f: f.kind in ('people', 'calendar')):
            prior = files.search(plan._start_domain(person) + [
                ('kind', '=', current.kind), ('id', '<', current.id)], order='id desc', limit=1)
            if prior and prior.state == 'removed' and not prior.confirmed_by:
                replaced[current.kind] = prior
        earlier = False
        if people and people.state != 'confirmed':
            previous = plan.env['pb.cs.upload'].search(plan._start_domain(person) + [
                ('kind', '=', 'people'), ('state', '=', 'confirmed'), ('current', '=', False)],
                order='confirmed_at desc, id desc', limit=1)
            if previous:
                count = previous.summary['people']
                earlier = self.env._('Confirmed earlier: %(file)s · %(who)s · %(date)s · %(people)s',
                    file=previous.name, who=previous.confirmed_by.name,
                    date=_when(self.env, previous.confirmed_at),
                    people=self.env._('1 person') if count == 1 else self.env._('%(count)s people', count=count))
        kept_parents = set()
        if people and people.removals_saved:
            extras = people.summary['extra']
            parents = {child: team['id'] for team in extras for child in team.get('children', [])}
            for child in set(parents).difference(people.remove_ids or []):
                while child in parents and parents[child] not in kept_parents:
                    child = parents[child]
                    kept_parents.add(child)
        missing = people.summary.get('missing', []) if people and (not person or person == plan.main_contact_id) else []
        counts = plan._start_counts()
        totals = dict(people=counts['hr.employee'], departments=counts['hr.department'], jobs=counts['hr.job'],
                      levels=counts['pb.job.level'], centres=counts['pb.cost.centre'], workplaces=counts['hr.work.location'],
                      managers=self.env._('Managers'), new=self.env._('New people'),
                      changed=self.env._('People to update'), unchanged=self.env._('In your file, no changes'))
        return dict(plan=plan, person=person, journey=plan._journey('start', person),
            page_title=self.env._('Start pack') + ' · Payobook',
            can_confirm=not person or person == plan.main_contact_id, basics=len(basics),
            done=len(basics & answered), first=(basics - answered)[:1].id,
            missing=missing[:20], missing_total=len(missing),
            more_names=self.env._('and %(count)s more', count=len(missing) - 20) if len(missing) > 20 else '',
            people=people, earlier=earlier, kept_parents=kept_parents, calendar=files.filtered(lambda u: u.kind == 'calendar'),
            change_labels={'job': self.env._('Jobs changing level'), 'code': self.env._('Cost centres changing name'),
                           'department': self.env._('Teams changing cost centre')},
            pay=files.filtered(lambda u: u.kind == 'pay'), totals=totals,
            columns=start_files.labels(plan.env, start_files.PEOPLE),
            required=dict(staff=self.env._('Staff number *'), name=self.env._('Full name *'),
                          department=self.env._('Department *')),
            replaced=replaced,
            kinds={key: counts[model] for key, model in MODELS.items()},
            handbooks=plan.env['pb.cs.source'].search_count(plan._library(person) + [('kind', '=', 'files')]),
            filled=len(answers.filtered(lambda a: a.fill_upload_id and not a._start_withdrawn()
                                        and (a.question_id in pay_fills or a.question_id._answer_band()[0] == 'files'))),
            fillable=len(assigned.filtered(lambda q: q._answer_band()[0] == 'files') | pay_fills),
            needed=len((questions - answered - paths).filtered(lambda q: q.band != 'later')) + int(pending_table),
            optional=len(questions.filtered(lambda q: q.band == 'later')))
