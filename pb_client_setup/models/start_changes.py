"""Apply a checked PeoplePlan and reverse its changes as one transaction."""
import logging
from collections import defaultdict
from contextlib import contextmanager

from psycopg2 import OperationalError

from odoo import SUPERUSER_ID, fields
from odoo.exceptions import UserError
from odoo.tools import SQL

from .start_people import MODELS, current

_logger = logging.getLogger(__name__)


@contextmanager
def optional_step(env, upload_id, step):
    """Keep failures of secondary work local. Let the framework retry concurrency errors."""
    try:
        with env.cr.savepoint():
            yield
    except OperationalError:
        raise
    except Exception:
        _logger.exception("Start pack upload %s failed to %s", upload_id, step)


# No model or field names are accepted from the client. Dependent records belong
# to the created employee, including a private work contact and schedule, if any.
DEPENDENTS = ('mail.alias', 'hr.version', 'resource.resource', 'res.partner', 'resource.calendar',
              'resource.calendar.attendance', 'resource.calendar.leaves',
              'pb.shift.pattern.member', 'pb.shift.pattern.team')
BOOKKEEPING = {
    'write_date', 'write_uid',  # ORM audit stamps on every nightly refresh
    'pb_paid_by_id', 'pb_paid_by_advance_id',  # _pb_cron_recompute_paid_by
    'pb_paid_by_rung', 'pb_paid_by_own',  # _pb_cron_recompute_paid_by
    'pb_paid_by_stale',  # _pb_mark_paid_by_stale and _pb_cron_recompute_paid_by
}
# The employee, time off and expenses models compute these from the manager.
MANAGER_DEPENDENTS = ('coach_id', 'leave_manager_id', 'expense_manager_id')
WRITES = {
    'hr.employee': {'name', 'work_email', 'pb_clock_code', 'payroll_country', 'date_of_joining',
                    'parent_id', *MANAGER_DEPENDENTS},
    'hr.version': {'department_id', 'work_location_id', 'job_id', 'contract_type_id', 'job_title'},
    'hr.department': {'active', 'pb_cost_centre_id'},
    'hr.job': {'pb_level_id'},
    'pb.cost.centre': {'name'},
}


class StartError(UserError):
    """A refusal safe to show on the contact page."""


def _mark(env, tracked, lock=False):
    """Check stored rows, including same-second changes. Never copy entire HR records into JSON."""
    env.flush_all()
    marks = {}
    for model, ids in tracked.items():
        if ids:
            ignored = BOOKKEEPING | {name for name, field in env[model]._fields.items()
                                     if field.compute and field.readonly}
            env.cr.execute(SQL("SELECT r.id, md5((to_jsonb(r) - %s::text[])::text) FROM %s r "
                               "WHERE r.id = ANY(%s) ORDER BY r.id %s",
                               sorted(ignored), SQL.identifier(env[model]._table), sorted(ids),
                               SQL('FOR UPDATE') if lock else SQL('')))
            marks[model] = {str(key): mark for key, mark in env.cr.fetchall()}
    return marks


def _files(env, tracked):
    files = defaultdict(set)
    for model, ids in tracked.items():
        if ids:
            for attachment in env['ir.attachment'].search([
                    ('res_model', '=', model), ('res_id', 'in', list(ids)), ('res_field', '!=', False)]):
                files[f'{model}:{attachment.res_id}'].add((attachment.res_field, attachment.checksum or ''))
    return {key: [list(pair) for pair in sorted(values)] for key, values in files.items()}


def _linked_work(env, created):
    """Polymorphic links have no foreign key. Store only IDs, never messages."""
    links = {}
    for model, ids in created.items():
        if not ids:
            continue
        for source, field in [('mail.message', 'model'), ('mail.activity', 'res_model'),
                              ('biz.approval.request', 'res_model')]:
            if source not in env:
                continue
            domain = [(field, '=', model), ('res_id', 'in', list(ids))]
            if source == 'mail.message':
                # message_post also accepts an internal note with its default
                # notification type. Exclude automatic field tracking.
                domain += ['|', ('message_type', 'in', ['comment', 'email', 'email_outgoing']),
                           '&', '&', '&', ('message_type', '=', 'notification'),
                           ('subtype_id', '=', env.ref('mail.mt_note').id),
                           ('author_id', '!=', False), ('tracking_value_ids', '=', False)]
            found = env[source].with_context(active_test=False).search(domain)
            if found:
                links[f'{model}:{source}'] = found.ids
    return links


def _check_work(env, created, prior):
    notes = people = approvals = 0
    for key, ids in _linked_work(env, created).items():
        count = len(set(ids) - set(prior.get(key, [])))
        if key.endswith(':biz.approval.request'):
            approvals += count
        elif key.startswith('hr.employee:'):
            people += count
        else:
            notes += count
    reasons = []
    if people:
        reasons.append(env._('Notes or tasks added to these people: %(count)s.', count=people))
    if notes:
        reasons.append(env._('Notes or tasks added to other records: %(count)s.', count=notes))
    if approvals:
        reasons.append(env._('Approval requests added: %(count)s.', count=approvals))
    if reasons:
        raise StartError(' '.join(reasons + [env._('Nothing was removed.')]))


def _manager_values(emp, values):
    # A manager is not an instruction to change approval rights.
    if 'parent_id' in values:
        for key in MANAGER_DEPENDENTS:
            if key in emp._fields:
                values.setdefault(key, emp[key].id)
    return values


class Changes:
    def __init__(self, env, additions):
        self.env = env
        self.created = defaultdict(list)
        self.before = defaultdict(dict)
        self.watch = defaultdict(set)
        self.sources = _sources(env)
        # A pre-existing row can acquire a new link during confirmation. It must
        # never be deleted as an automatic side effect. Snapshot the ID bounds
        # in the same transaction before creating any records.
        self.bounds = {}
        possible = {MODELS[key] for key, names in additions.items() if names}
        if 'hr.employee' in possible:
            possible.update(DEPENDENTS)
        if 'hr.job' in possible:
            possible.add('mail.alias')
        targets = [env[m]._table for m in possible if m in env]
        tables = {'ir_attachment'} | {src for _, src, _ in _relations(env, targets) if src in self.sources}
        tables = sorted(tables)
        for offset in range(0, len(tables), 100):
            env.cr.execute(SQL(' UNION ALL ').join(
                SQL("SELECT %s, COALESCE(max(id), 0) FROM %s", table, SQL.identifier(table))
                for table in tables[offset:offset + 100]))
            self.bounds.update(env.cr.fetchall())

    def add(self, records):
        self.created[records._name].extend(records.ids)
        self.watch[records._name].update(records.ids)
        return records

    def remember(self, rec, keys):
        if rec.id in self.watch[rec._name] and str(rec.id) not in self.before.get(rec._name, {}):
            return
        old = self.before[rec._name].setdefault(str(rec.id), {})
        for key in keys:
            old.setdefault(key, current(rec, key))
        self.watch[rec._name].add(rec.id)

    def update(self, rec, vals):
        vals = {key: value for key, value in vals.items() if current(rec, key) != value}
        if not vals:
            return
        self.remember(rec, vals)
        if rec._name == 'hr.employee':
            if 'name' in vals:
                self.watch['resource.resource'].add(rec.resource_id.id)
            if 'work_email' in vals:
                self.watch['res.partner'].add(rec.work_contact_id.id)
        if rec._name == 'hr.version' and 'job_id' in vals and 'job_title' in rec._fields:
            self.remember(rec, ['job_title'])
        rec.write(vals)

    def managers(self, links):
        groups = defaultdict(list)
        staff = self.env['hr.employee']
        protected = [staff._fields[k] for k in MANAGER_DEPENDENTS if k in staff._fields]
        for emp, manager in links:
            self.remember(emp, ['parent_id', *(f.name for f in protected)])
            groups[manager].append(emp.id)
        for manager, ids in groups.items():
            group = staff.browse(ids)
            group.flush_recordset([field.name for field in protected])
            # Protect different coaches and approvers from recomputation in one batch.
            # hr_holidays also explicitly assigns a manager's user to empty
            # approvals. In that case keep empty approvals explicitly empty.
            with self.env.protecting(protected, group):
                if manager and 'leave_manager_id' in staff._fields and staff.browse(manager).user_id:
                    empty = group.filtered(lambda e: not e.leave_manager_id)
                    if empty:
                        empty.write({'parent_id': manager, 'leave_manager_id': False})
                        group -= empty
                if group:
                    group.write({'parent_id': manager})

    def finish(self):
        came_with = defaultdict(set)
        for _, source, ids, _ in _references(self.env, self.created, self.sources):
            model = self.sources.get(source)
            if not model or source not in self.bounds:
                continue
            new = [i for i in ids if i > self.bounds[source] and i not in self.watch[model]]
            if new:
                rows = self.env[model].browse(new)
                if 'company_id' in rows._fields and rows.company_id - self.env.company:
                    raise StartError(self.env._('A linked record belongs to another company. Check the company and try again.'))
                came_with[model].update(new)
                self.watch[model].update(new)
        created = {model: set(ids) for model, ids in self.created.items()}
        for model, ids in came_with.items():
            created.setdefault(model, set()).update(ids)
        return {**self.created, 'work': _linked_work(self.env, created),
                'before': dict(self.before), 'after': _mark(self.env, self.watch),
                'files': _files(self.env, self.watch),
                'came_with': {model: sorted(ids) for model, ids in came_with.items()}}


def apply_people(preview, remove, upload_id):
    env, company = preview.env, preview.company
    journal = Changes(env, preview.summary['additions'])
    records, names, links = preview.records, preview.names, preview.links
    # These two facades check the actual user's HR groups even under sudo.
    # Only these fixed operations need the system user. Keep the one-company context.
    service = None
    if names['level'] or names['code'] or names['job']:
        service = env['pb.org.structure'].with_user(SUPERUSER_ID).with_company(company)
    domain = [('company_id', '=', company.id)]
    for token, name in names['level'].items():
        if token not in records['level']:
            service.save_level(dict(name=name, company_id=company.id))
            level = env['pb.job.level'].search(domain + [('name', '=', name)])
            level.ensure_one()
            records['level'][token] = journal.add(level)
    for token in preview.order:
        if token not in records['department']:
            parent = records['department'].get(preview.parents.get(token))
            dept = env['hr.department'].create(dict(name=names['department'][token],
                parent_id=parent.id if parent else False, company_id=company.id))
            records['department'][token] = journal.add(dept)
    for token, code in names['code'].items():
        title = links['code'].get(token)
        if token not in records['code']:
            service.save_cost_centre(dict(code=code, name=title or code, company_id=company.id))
            centre = env['pb.cost.centre'].search(domain + [('code', '=', code)])
            centre.ensure_one()
            records['code'][token] = journal.add(centre)
        elif title:
            journal.update(records['code'][token], {'name': title})
    for token, code in links['department'].items():
        dept = records['department'][token]
        centre = records['code'][code]
        if dept.pb_cost_centre_id != centre:
            journal.remember(dept, ['pb_cost_centre_id'])
            service.set_team_cost_centre(dept.id, centre.id)
    for token, name in names['workplace'].items():
        if token not in records['workplace']:
            locations = env['hr.work.location']
            values = dict(name=name, company_id=company.id)
            if 'location_type' in locations._fields:
                values['location_type'] = 'office'
            if 'address_id' in locations._fields:
                values['address_id'] = company.partner_id.id
            location = locations.create(values)
            records['workplace'][token] = journal.add(location)
    for token, name in names['job'].items():
        level = records.get('level', {}).get(links['job'].get(token))
        if token in records['job']:
            if level:
                journal.update(records['job'][token], {'pb_level_id': level.id})
            continue
        job = env['hr.job'].browse(service.add_job(dict(name=name, level_id=level.id if level else False))['id'])
        if job.company_id != company or job.name != name:
            raise StartError(env._('Check the job names and try again.'))
        if job.no_of_recruitment and not service.env['pb.orgchart'].close_role(job.id).get('ok'):
            raise StartError(env._('We could not close hiring for a new job. Nothing was saved.'))
        if not job.pb_hiring_pause_self:
            service.set_pause('role', job.id, True, env._('This job was added during company setup.'))
        if (job.no_of_recruitment or not job.pb_hiring_pause_self or not job.pb_hiring_paused
                or ('is_published' in job._fields and job.is_published)):
            raise StartError(env._('We could not close hiring for a new job. Nothing was saved.'))
        records['job'][token] = journal.add(job)
        if 'alias_id' in job._fields and job.alias_id:
            journal.add(job.alias_id)

    new = []
    people = dict(preview.matches)
    for row in preview.rows:
        number = row['staff']
        values = preview.values(row)
        values.pop('parent_id', None)
        employee = people.get(number)
        if not employee:
            new.append(dict(values, employee_id=number, barcode=preview.badges[number], company_id=company.id))
        else:
            # Write the version fields on the version itself. A department
            # correction must not subscribe existing users to other channels.
            version = {k: values.pop(k) for k in WRITES['hr.version'] if k in values}
            journal.update(employee.version_id, version)
            journal.update(employee, values)
    if new:
        calendars = env['resource.calendar'].with_context(active_test=False).search(domain)
        teams = env['pb.shift.pattern.team'].search(domain) if 'pb.shift.pattern.team' in env else None
        numbers = [v['employee_id'] for v in new]
        added = journal.add(env['hr.employee'].with_context(salary_simulation=True).create(new))
        if added.company_id != company or added.user_id or (
                'contract_date_start' in added._fields and added.filtered('contract_date_start')):
            raise StartError(env._('Check the new employee records. Nothing was saved.'))
        # Quiet creation skips the holiday hook along with onboarding mail.
        # Use the installed generator only for this company's new employees.
        with optional_step(env, upload_id, 'generate holiday timesheets'):
            leaves = env['resource.calendar.leaves']
            if (hasattr(leaves, '_generate_public_time_off_timesheets')
                    and company.internal_project_id and company.leave_timesheet_task_id):
                holidays = leaves.search(domain + [('resource_id', '=', False),
                    ('calendar_id', 'in', [False, *added.resource_calendar_id.ids]),
                    ('date_from', '>=', fields.Datetime.today())])
                if holidays:
                    holidays._generate_public_time_off_timesheets(added.with_env(env))
        journal.add(added.resource_id)
        journal.add(added.version_ids if 'version_ids' in added._fields else added.version_id)
        if 'work_contact_id' in added._fields:
            journal.add(added.work_contact_id)
        copied = added.resource_calendar_id.filtered(lambda cal: cal.company_id == company) - calendars
        if copied:
            journal.add(copied)
            for field in ('attendance_ids', 'global_leave_ids'):
                if field in copied._fields:
                    journal.add(copied[field])
        if teams is not None:
            members = env['pb.shift.pattern.member'].search([('employee_id', 'in', added.ids)])
            journal.add(members)
            journal.add(members.team_id - teams)
        people.update(zip(numbers, added))
    # Break old edges first so a valid reorganisation cannot create a temporary loop.
    managers = []
    for row in preview.rows:
        if row.get('manager'):
            emp = people[row['staff']]
            mgr = people.get(row['manager']) or preview.index[row['manager']][1]
            if emp.parent_id != mgr:
                managers.append((emp, mgr.id))
    journal.managers((emp, False) for emp, _ in managers if emp.parent_id)
    journal.managers(managers)
    if remove:
        if env['hr.employee'].with_context(active_test=False).search_count(domain + [
                ('active', '=', True), ('department_id', 'child_of', list(remove))], limit=1):
            raise StartError(env._('A department now has people. Check the file again.'))
        if env['hr.department'].search_count(domain + [
                ('parent_id', 'in', list(remove)), ('id', 'not in', list(remove))], limit=1):
            raise StartError(env._('Keep the parent department while a smaller department stays.'))
        for rec in preview.existing['department'].filtered(lambda d: d.id in remove):
            journal.update(rec, {'active': False})
    return journal.finish()


def _in_use(env, target, source, count):
    items = {'hr_employee': env._('People'), 'hr_department': env._('Departments'),
             'hr_job': env._('Jobs'), 'hr_work_location': env._('Workplaces'),
             'pb_cost_centre': env._('Cost centres'), 'pb_job_level': env._('Job levels')}
    kinds = {'hr_employee': env._('employee records'), 'hr_version': env._('employee records'),
             'hr_payslip': env._('payslips'), 'hr_leave': env._('leave requests'),
             'hr_leave_allocation': env._('leave balances'), 'account_analytic_line': env._('timesheets'),
             'documents_document': env._('documents'), 'ir_attachment': env._('documents'),
             'hr_department': env._('departments'), 'hr_expense': env._('expenses'),
             'hr_attendance': env._('attendance records'), 'hr_contract': env._('contracts')}
    kind = kinds.get(source)
    if not kind:
        model = next((m for m in env.registry if env[m]._table == source), None)
        kind = env['ir.model']._get(model).name if model else env._('other records')
    raise StartError(env._('%(items)s used by %(kind)s: %(count)s. Nothing was removed.',
                           items=items.get(target, env._('Records')), kind=kind, count=count))


def _sources(env):
    # Never collect timesheet IDs or marks. Once holiday lines are removed,
    # the reference scan still counts ordinary timesheets and blocks Undo.
    return {env[m]._table: m for m in env.registry
            if m != 'account.analytic.line' and env[m]._auto and not env[m]._abstract}


def _relations(env, tables):
    env.cr.execute("""
        SELECT dst.relname, src.relname, col.attname
          FROM pg_constraint c JOIN pg_class dst ON dst.oid=c.confrelid
          JOIN pg_class src ON src.oid=c.conrelid
          JOIN pg_attribute col ON col.attrelid=c.conrelid AND col.attnum=c.conkey[1]
         WHERE c.contype='f' AND dst.relname=ANY(%s) AND pg_table_is_visible(src.oid)
         ORDER BY dst.relname, src.relname, col.attname
    """, [list(tables)])
    return env.cr.fetchall()


def _references(env, created, sources):
    """Same inbound reference scan at confirm and undo, including id-less relation tables."""
    env.flush_all()
    tables = {env[m]._table: ids for m, ids in created.items() if ids}
    for model, ids in created.items():
        attachments = env['ir.attachment'].search([
            ('res_model', '=', model), ('res_id', 'in', ids), ('res_field', '=', False),
            ('id', 'not in', created.get('ir.attachment', []))])
        if attachments:
            yield env[model]._table, 'ir_attachment', attachments.ids, len(set(attachments.mapped('res_id')))
    for target, source, field in _relations(env, tables):
        skip = SQL("AND id != ALL(%s)", tables[source]) if source in tables else SQL('')
        ids = SQL("array_agg(id)") if source in sources else SQL("NULL")
        env.cr.execute(SQL("SELECT %s, count(DISTINCT %s) FROM %s WHERE %s = ANY(%s) %s",
                           ids, SQL.identifier(field), SQL.identifier(source), SQL.identifier(field), tables[target], skip))
        keys, count = env.cr.fetchone()
        if count:
            yield target, source, keys or [], count


def _check_references(env, created):
    for target, source, _, count in _references(env, created, _sources(env)):
        _in_use(env, target, source, count)


def undo_people(plan, log):
    env = plan.with_context(active_test=False).env
    created = {m: log[m] for m in (*MODELS.values(), *DEPENDENTS) if log.get(m)}
    before = log.get('before', {})
    if 'files' not in log or 'after' not in log:
        raise StartError(env._('This file was confirmed before removal was possible. Remove its records by hand in People and Departments.'))
    # Older confirmations included transient timesheet IDs. Ignore those
    # snapshots too. Any ordinary line still blocks the reference check.
    expected = dict(log['after'])
    expected.pop('account.analytic.line', None)
    people = created.get('hr.employee', [])
    if people:
        contracts = None
        if 'hr.contract' in env and 'employee_id' in env['hr.contract']._fields:
            contracts = env['hr.contract'].search([('employee_id', 'in', people)])
        contracted = set(contracts.employee_id.ids if contracts else [])
        if 'hr.version' in env and 'contract_date_start' in env['hr.version']._fields:
            contracted.update(env['hr.version'].search([('employee_id', 'in', people),
                                                        ('contract_date_start', '!=', False)]).employee_id.ids)
        if contracted:
            raise StartError(env._('People who now have a contract: %(count)s. Nothing was removed.', count=len(contracted)))
    came_with = dict(log.get('came_with', {}))
    came_with.pop('account.analytic.line', None)
    if came_with:
        # The journal is private. Still require each automatic row to have a
        # real inbound link and a saved mark before allowing its removal.
        sources = _sources(env)
        linked = defaultdict(set)
        for _, source, ids, _ in _references(env, created, sources):
            if source in sources:
                linked[sources[source]].update(ids)
        for model, ids in came_with.items():
            if not set(ids) <= linked[model] or not set(map(str, ids)) <= expected.get(model, {}).keys():
                raise StartError(env._('The records no longer match this file. Check the changes in People and Departments.'))
            created[model] = created.get(model, []) + ids
    tracked = {m: list(map(int, ids)) for m, ids in expected.items() if m in (*MODELS.values(), *DEPENDENTS, *came_with)}
    for model, ids in created.items():
        if not set(ids) <= set(tracked.get(model, [])):
            raise StartError(env._('The records no longer match this file. Check the changes in People and Departments.'))
        if model in MODELS.values() and env[model].browse(ids).exists().company_id - plan.company_id:
            raise StartError(env._('The records no longer match this file. Check the changes in People and Departments.'))
    for model, rows in before.items():
        if model not in WRITES or not set(rows) <= set(expected.get(model, {})):
            raise StartError(env._('The records no longer match this file. Check the changes in People and Departments.'))
    actual = _mark(env, tracked, lock=True)
    if _files(env, tracked) != log['files']:
        raise StartError(env._('Files were added or changed. Nothing was removed.'))
    changed = {model: {int(key) for key, mark in marks.items() if actual.get(model, {}).get(key) != mark}
               for model, marks in expected.items()}
    # The same edit can change both the employee and the resource or version
    # behind it. Count the person once, including edits made on the version.
    employees = set(changed.get('hr.employee', ()))
    if changed.get('hr.version'):
        employees.update(env['hr.version'].browse(list(changed['hr.version'])).exists().employee_id.ids)
    if changed.get('resource.resource'):
        employees.update(env['hr.employee'].search([('company_id', '=', plan.company_id.id),
            ('resource_id', 'in', list(changed['resource.resource']))]).ids)
    if employees:
        raise StartError(env._('People changed or deleted since this upload: %(count)s. Nothing was removed.',
                               count=len(employees)))
    count = sum(map(len, changed.values()))
    if count:
        raise StartError(env._('Records changed or deleted since this upload: %(count)s. Nothing was removed.',
                               count=count))
    _check_work(env, created, log.get('work', {}))
    # Undo restores the old links before checking for outside uses. The caller
    # keeps these writes and all deletions inside the very same savepoint.
    for key, vals in before.get('hr.employee', {}).items():
        if 'parent_id' in vals:
            emp = env['hr.employee'].browse(int(key))
            emp.write(_manager_values(emp, {'parent_id': False}))
    for model, rows in before.items():
        for key, vals in rows.items():
            rec = env[model].browse(int(key))
            if not set(vals) <= WRITES[model] or rec.company_id != plan.company_id:
                raise StartError(env._('The records no longer match this file. Check the changes in People and Departments.'))
            rec.write(_manager_values(rec, dict(vals)) if model == 'hr.employee' else vals)
    if people and 'account.analytic.line' in env and 'global_leave_id' in env['account.analytic.line']._fields:
        # Clear the link before unlinking, as required by project_timesheet_holidays.
        lines = env['account.analytic.line'].search([('company_id', '=', plan.company_id.id),
            ('employee_id', 'in', people), ('global_leave_id', '!=', False)])
        if lines:
            try:
                lines.write({'global_leave_id': False})
                lines.unlink()
            except OperationalError:
                raise
            except Exception as exc:
                raise StartError(env._(
                    'Timesheet lines for public holidays could not be removed. Nothing was changed.')) from exc
    _check_references(env, created)
    for model, ids in came_with.items():
        env[model].browse(ids).exists().unlink()
    for model in ('pb.shift.pattern.member', 'pb.shift.pattern.team', 'hr.employee',
                  'hr.version', 'res.partner', 'resource.calendar.leaves', 'resource.calendar.attendance',
                  'resource.calendar', 'hr.job', 'hr.work.location', 'hr.department', 'pb.cost.centre', 'pb.job.level'):
        if created.get(model):
            records = env[model].browse(created[model]).exists()
            if records:
                records.unlink()
