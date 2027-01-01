"""Start pack acceptance checks, using the same service and HTTP routes as the two readers."""
from base64 import b64encode
from datetime import date, time, timedelta
from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import patch
from zipfile import ZipFile

from lxml import html
from openpyxl import Workbook, load_workbook

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tools import SQL

from ..models import start_changes, start_pack
from ..models.start_files import MAX_SIZE, PEOPLE

START = '/client-setup/start'
HEADER = ['Staff number', 'Full name', 'Department', "Manager's staff number"]
ONE = ['SP-001', 'Lee Lake', 'Packing']


def packed(book):
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def workbook(rows, headings=HEADER):
    book = Workbook()
    book.active.append(headings)
    for row in rows:
        book.active.append(row)
    return packed(book)


@tagged('post_install', '-at_install')
class TestStartPack(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env['ir.config_parameter'].sudo()
        params.set_param('pb_settings.live', False)
        params.set_param('pb_tenancy.seat_limit', '0')
        cls.company = cls.env['res.company'].create(dict(name='Paper Blossom', country_id=cls.env.ref('base.vn').id))
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.admin._admin_plan()
        cls.plan.mode = 'client'
        cls.plan.area_ids.write({'enabled': True})
        cls.password = token_urlsafe(28)
        cls.main = cls._contact(cls.plan, 'main')
        cls.plan.main_contact_id = cls.main
        cls.client = cls.env['pb.cs.plan'].with_user(cls.main.user_id)

    @classmethod
    def _contact(cls, plan, name):
        user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
            name=name, login='start-' + name + '@example.invalid', password=cls.password, lang='en_US',
            company_id=plan.company_id.id, company_ids=[Command.set(plan.company_id.ids)],
            group_ids=[Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]))
        return cls.env['pb.cs.contact'].create(dict(plan_id=plan.id, email=user.login, name=name, user_id=user.id))

    def _login(self, contact):
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=contact.user_id.login, password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0], redirect='/client-setup'))
        page = self.url_open(START)
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="people"', page.text)
        return html.fromstring(page.content).xpath('//input[@name="csrf_token"]/@value')[0]

    def _upload(self, rows=(ONE,), headings=HEADER):
        return self.client._start_upload('people', 'People.xlsx', workbook(rows, headings))

    def _confirm(self, upload):
        self.assertFalse(upload.problems)
        self.client.start_pack_action(upload.id, upload.revision, 'confirm')
        self.assertEqual(upload.state, 'confirmed')

    def _undo(self, upload):
        self.admin.start_pack_action(upload.id, upload.revision, 'undo')

    def _records(self, model):
        return self.env[model].sudo().search([('company_id', '=', self.company.id)])

    def _side_effects(self):
        self.env.flush_all()
        counts = {m: self.env[m].sudo().with_context(active_test=False).search_count([])
                  for m in ('mail.mail', 'res.users', 'hr.contract') if m in self.env}
        counts['contracts on versions'] = self.env['hr.version'].sudo().search_count([('contract_date_start', '!=', False)])
        return counts

    def test_01_contact_can_read_but_cannot_confirm(self):
        helper = self._contact(self.plan, 'helper')
        reader = self.client.with_user(helper.user_id)
        data = workbook([ONE])
        u = reader._start_upload('people', 'Team.xlsx', data)
        self.assertEqual(reader._start_page()['people'].summary['new'], 1)
        self.assertEqual(reader._start_download(u.id).raw, data)
        with self.assertRaisesRegex(AccessError, 'main contact'):
            reader.start_pack_action(u.id, u.revision, 'confirm')
        with self.assertRaises(AccessError):
            u.with_user(helper.user_id).read(['rows'])
        self.assertFalse(self._records('hr.employee'))
        self._confirm(u)
        self.assertEqual(u.confirmed_by, self.main.user_id)
        self.assertTrue(u.confirmed_at)
        self.assertEqual(u.uploaded_by, helper.user_id)
        with self.assertRaises(AccessError):
            self.client.start_pack_action(u.id, u.revision, 'undo')

    def test_staff_roles_and_stored_values_only(self):
        def employee_service(login, manager=False):
            groups = self.env.ref('base.group_user')
            if manager:
                groups |= self.env.ref('pb_client_setup.group_cs_manager')
            user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
                name=login, login=login + '@example.invalid', company_id=self.company.id,
                company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(groups.ids)]))
            return self.env['pb.cs.plan'].with_user(user).with_context(allowed_company_ids=self.company.ids)

        analyst = employee_service('start-analyst')
        manager = employee_service('start-manager', manager=True)
        u = self._upload()
        self.plan.analyst_id = analyst.env.user
        with self.assertRaises(AccessError):
            analyst.start_pack_action(u.id, u.revision, 'confirm')
        self.plan.mode = 'analyst'
        analyst.with_context(default_barcode='Wrong', default_user_id=analyst.env.uid).start_pack_action(
            u.id, u.revision, 'confirm')
        self.assertEqual(u.confirmed_by, analyst.env.user)
        self.assertFalse(self._records('hr.employee').user_id)
        self.assertEqual(self._records('hr.employee').employee_id, ONE[0])
        self.assertEqual(self._records('hr.employee').barcode, 'SP001')
        with self.assertRaises(AccessError):
            analyst.start_pack_action(u.id, u.revision, 'undo')
        manager.start_pack_action(u.id, u.revision, 'undo')
        self.assertFalse(self._records('hr.employee'))
        again = self._upload()
        manager.start_pack_action(again.id, again.revision, 'confirm')
        self.assertEqual(again.confirmed_by, manager.env.user)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        with self.assertRaisesRegex(UserError, 'live'):
            self._undo(again)

    def test_02_other_company_on_every_route(self):
        other = self.env['res.company'].create(dict(name='Blue Kite'))
        plan = self.env['pb.cs.plan'].with_company(other)._admin_plan()
        contact = self._contact(plan, 'other')
        plan.main_contact_id = contact
        u = self._upload()
        reader = self.client.with_user(contact.user_id)
        with self.assertRaises(AccessError):
            reader._start_download(u.id)
        with self.assertRaises(AccessError):
            reader.start_pack_action(u.id, u.revision, 'confirm')
        token = self._login(contact)
        forged = dict(item=u.id, plan_id=self.plan.id, company_id=self.company.id, revision=u.revision)
        self.assertEqual(self.url_open(START + '/file', params=forged, allow_redirects=False).status_code, 403)
        page = self.url_open(START, params=forged)
        self.assertIn(other.name, page.text)
        self.assertNotIn(u.name, page.text)
        self.env['hr.department'].create(dict(name='Paper only', company_id=self.company.id))
        template = self.url_open(START + '/template', params=dict(forged, kind='people'))
        guide = load_workbook(BytesIO(template.content)).active
        self.assertFalse(any('Paper only' in row for row in guide.values))
        for action in ('confirm', 'match', 'remove_pay'):
            response = self.url_open(START + '/check', data=dict(forged, action=action, csrf_token=token),
                                     allow_redirects=False)
            self.assertEqual(response.status_code, 403)
            self.assertNotIn(u.name, response.text)
        response = self.url_open(START + '/upload', data=dict(forged, kind='people', csrf_token=token),
                                 files={'file': ('Other.xlsx', workbook([ONE]))}, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(reader._start_page()['people'].plan_id, plan)
        self.assertEqual(self.client._start_page()['people'], u)
        self.assertFalse(self._records('hr.employee'))

    def test_03_live_blocks_confirm_and_upload(self):
        u = self._upload()
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        for service in (self.client, self.admin):
            with self.assertRaisesRegex(UserError, 'live'):
                service.start_pack_action(u.id, u.revision, 'confirm')
            with self.assertRaisesRegex(UserError, 'live'):
                service._start_upload('pay', 'Month.csv', b'example')
        self.assertEqual(u.state, 'read')
        self.assertFalse(self._records('hr.employee'))

    def test_04_05_06_company_counts_closed_jobs_replay_and_no_mail(self):
        headings = HEADER + ['Part of', 'Job title', 'Job level', 'Workplace', 'Cost centre code',
                             'Cost centre name', 'Work email', 'Country of work', 'Start date', 'Clock number']
        rows = [[f'SP-{n:03}', f'Person {n}', f'Team {n % 4}', f'SP-{n % 3:03}' if n >= 3 else '',
                 'Operations', 'Leader' if n < 3 else 'Packer', 'SP Senior' if n < 3 else 'SP Junior',
                 f'Store {n % 2}', f'C{n % 4}', f'Unit {n % 4}', f'person{n}@example.invalid',
                 'VN', date(2026, 3, 1), str(81000 + n)] for n in range(120)]
        expected = {'people': 'hr.employee', 'departments': 'hr.department', 'jobs': 'hr.job',
                    'levels': 'pb.job.level', 'centres': 'pb.cost.centre', 'workplaces': 'hr.work.location'}
        baseline = {m: self._records(m) for m in expected.values()}
        counts = self._side_effects()
        u = self._upload(rows, headings)
        for key, count in dict(people=120, departments=5, jobs=2, levels=2, centres=4,
                              workplaces=2, managers=3, new=120, changed=0, unchanged=0).items():
            self.assertEqual(u.summary[key], count, key)
        for model, original in baseline.items():
            self.assertEqual(self._records(model), original)
        revision = u.revision
        self._confirm(u)
        self.assertEqual(self._side_effects(), counts)
        for key, model in expected.items():
            created = self.env[model].sudo().browse(u.created[model]).exists()
            self.assertEqual(len(created), u.summary[key], model)
            self.assertEqual(set(created.ids), set((self._records(model) - baseline[model]).ids))
            self.assertEqual(created.company_id, self.company)
        staff = {e.employee_id: e for e in self._records('hr.employee')}
        for row in rows:
            e = staff[row[0]]
            self.assertFalse(e.user_id)
            self.assertEqual(e.barcode, row[0].replace('-', ''))
            self.assertEqual(e.parent_id.employee_id or '', row[3])
            self.assertEqual(e.department_id.parent_id.name, row[4])
            self.assertEqual(e.job_id.pb_level_id.name, row[6])
            self.assertEqual(e.work_location_id.address_id, self.company.partner_id)
            self.assertEqual(e.department_id.pb_cost_centre_id.code, row[8])
            self.assertEqual(e.work_email, row[10])
            self.assertEqual(e.date_of_joining, row[12])
            self.assertEqual(e.pb_clock_code, row[13])
        for job in self._records('hr.job') - baseline['hr.job']:
            self.assertFalse(job.no_of_recruitment)
            self.assertTrue(job.pb_hiring_paused)
            if 'is_published' in job._fields:
                self.assertFalse(job.is_published)
        for rev, reason in ((revision, 'This file changed'), (u.revision, 'Check the file before confirming it')):
            with self.assertRaisesRegex(UserError, reason):
                self.client.start_pack_action(u.id, rev, 'confirm')
            for model, original in baseline.items():
                self.assertEqual(set((self._records(model) - original).ids), set(u.created[model]))
        rows[-1][1] = 'Changed name'
        again = self._upload(rows, headings)
        self.assertEqual([again.summary[k] for k in ('new', 'changed', 'unchanged')], [0, 1, 119])
        self._confirm(again)
        self.assertFalse(any(again.created.get(m) for m in expected.values()))
        employee = staff[rows[-1][0]]
        self.assertEqual(again.created['before'], {'hr.employee': {str(employee.id): {'name': 'Person 119'}}})
        self.assertEqual(employee.name, 'Changed name')
        self.assertEqual(self._side_effects(), counts)
        self._undo(again)
        self.assertEqual(employee.name, 'Person 119')

    def test_07_row_errors_and_stale_files(self):
        first = self._upload()
        for rows, line, phrase in [
            ([ONE + ['SP-002'], ['SP-002', 'Ari', 'Store', ONE[0]]], 3, 'Lee Lake and Ari report to each other. Change one manager.'),
            ([ONE, ONE], 3, 'more than once'), ([ONE[:2]], 2, 'Fill in'),
            ([ONE + ['Missing']], 2, 'manager'), ([['', 'Ari', 'Store']], 2, 'Fill in'),
            ([['SP-002', '', 'Store']], 2, 'Fill in')]:
            u = self._upload(rows)
            self.assertTrue(any(p['row'] == line and phrase in p['message'] for p in u.problems), u.problems)
            with self.assertRaises(UserError):
                self.client.start_pack_action(u.id, u.revision, 'confirm')
        u = self._upload([ONE + ['', 'wrong', 'unknown', 'other']], HEADER + ['Start date', 'Country', 'Late group'])
        self.assertEqual({p['column'] for p in u.problems}, {'Start date', 'Country of work', 'Late rule group'})
        self.assertFalse(first.current)
        with self.assertRaises(UserError):
            self.client.start_pack_action(first.id, first.revision, 'confirm')
        self.assertFalse(self._records('hr.employee'))

    def test_08_local_headings_rematch_and_merge(self):
        for headings in (['Mã NV', 'Họ tên', 'Bộ phận'], ['Nomor karyawan', 'Nama lengkap', 'Departemen']):
            u = self._upload([ONE + ['Packer'], ['SP-002', 'Ari', 'Packign', 'Packr']], headings + ['Custom'])
            self.assertEqual(u.columns, dict(zip(headings + ['Custom'], ('staff', 'name', 'department', ''))))
            self.assertNotIn('job', u.rows[0])
            rev = u.revision
            self.client._start_rematch(u.id, rev, dict(u.columns, Custom='job'))
            self.assertEqual(u.rows[0]['job'], 'Packer')
            self.assertEqual(len(u.summary['offers']), 2)
            with self.assertRaises(UserError):
                self.client.start_pack_action(u.id, rev, 'confirm')
            self.client._start_rematch(u.id, u.revision, u.columns, [0])
            self.client._start_rematch(u.id, u.revision, u.columns, [0])
            self.assertEqual((u.summary['departments'], u.summary['jobs']), (1, 1))
            self.assertFalse(u.problems)

    def test_09_seat_limit(self):
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_tenancy.seat_limit', '1')
        u = self._upload([ONE, ['SP-002', 'Ari', 'Store']])
        self.assertTrue(any('allows 1 person.' in p['message'] and p['row'] >= 2 for p in u.problems), u.problems)
        with self.assertRaises(UserError):
            self.client.start_pack_action(u.id, u.revision, 'confirm')
        self.assertFalse(self._records('hr.employee'))

    def test_10_undo_and_archiving(self):
        empty, keep, occupied = self.env['hr.department'].create([
            dict(company_id=self.company.id, name=n) for n in ('Administration', 'Spare', 'Office')])
        existing = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Ari', company_id=self.company.id, department_id=occupied.id, employee_id='SP-000', barcode='SP000'))
        u = self._upload([ONE + ['SP-000', 'Packer', 'Junior', 'Office', 'C01']],
                         HEADER + ['Job title', 'Job level', 'Workplace', 'Cost centre code'])
        self.assertIn(existing.name, u.summary['missing'])
        self.assertFalse(u.remove_ids or u.removals_saved)
        allowed = {d['id'] for d in u.summary['extra'] if d['removable']}
        self.assertTrue({empty.id, keep.id} <= allowed)
        self.assertNotIn(occupied.id, allowed)
        self.client._start_removals(u.id, u.revision, [empty.id])
        self._confirm(u)
        self.assertFalse(empty.active)
        self.assertTrue(keep.active and occupied.active)
        self.assertEqual(self.env['hr.employee'].browse(u.created['hr.employee']).parent_id, existing)
        review = self.plan._start_review(True)[0]
        self.assertTrue(review['undo'] and review['at'] and review['counts'])
        self.assertEqual(review['by'], self.main.user_id.name)
        self._undo(u)
        self.assertTrue(empty.active and existing.active)
        self.assertEqual(u.state, 'removed')
        for model, ids in u.created.items():
            if model in self.env:  # other keys hold the journal (before, after, files, work, came_with)
                self.assertFalse(self.env[model].browse(ids).exists(), model)

    def test_10_legacy_match_keeps_blank_details_and_restores_team(self):
        old = self.env['hr.department'].create(dict(name='Original', company_id=self.company.id))
        emp = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Original name', company_id=self.company.id, department_id=old.id,
            barcode='SPOTHER', pb_source_ref=ONE[0], work_email='person@example.invalid'))
        u = self._upload([ONE + ['', '']], HEADER + ['Work email'])
        self.assertEqual((u.summary['new'], u.summary['changed']), (0, 1))
        self.client._start_removals(u.id, u.revision, [old.id])
        self._confirm(u)
        self.assertFalse(old.active)
        self.assertEqual(emp.department_id.name, ONE[2])
        self.assertEqual(emp.work_email, 'person@example.invalid')
        self.assertEqual(emp.barcode, 'SPOTHER')
        self._undo(u)
        self.assertTrue(old.active)
        self.assertEqual(emp.department_id, old)
        self.assertEqual(emp.name, 'Original name')

    def test_10_contract_stops_entire_undo(self):
        u = self._upload([ONE, ['SP-002', 'Ari', 'Store']])
        self._confirm(u)
        staff = self.env['hr.employee'].browse(u.created['hr.employee'])
        self.env['hr.contract'].with_company(self.company).create(dict(name='Example contract',
            employee_id=staff[1].id, company_id=self.company.id, wage=10000, state='draft', date_start='2026-01-01'))
        with self.assertRaises(UserError) as error:
            self._undo(u)
        self.assertEqual(str(error.exception), 'People who now have a contract: 1. Nothing was removed.')
        self.assertEqual(staff.exists(), staff)
        self.assertEqual(u.state, 'confirmed')
        self.assertEqual(len(staff.department_id), 2)

    def test_10_changed_and_in_use(self):
        u = self._upload()
        self._confirm(u)
        emp = self.env['hr.employee'].browse(u.created['hr.employee'])
        self.env['hr.employee'].with_company(self.company).create(dict(
            name='Ari', company_id=self.company.id, department_id=emp.department_id.id))
        with self.assertRaises(UserError) as error:
            self._undo(u)
        self.assertEqual(str(error.exception), 'Departments used by employee records: 1. Nothing was removed.')
        emp.name = 'A different name'
        with self.assertRaises(UserError) as error:
            self._undo(u)
        self.assertEqual(str(error.exception), 'People changed or deleted since this upload: 1. Nothing was removed.')
        self.assertTrue(emp.exists() and emp.department_id.exists())

    def test_11_round_trip_and_calendar(self):
        self.env['hr.department'].create(dict(company_id=self.company.id, name='Office'))
        book = load_workbook(BytesIO(self.client._start_template('people')))
        sheet = book.worksheets[1]
        self.assertEqual([cell.value for cell in sheet[2]], [c[0] for c in PEOPLE])
        self.assertGreaterEqual(len(sheet.data_validations.dataValidation), 3)
        sheet.append([ONE[0], ONE[1], '', ONE[2]])
        u = self.client._start_upload('people', 'Staff.xlsx', packed(book))
        self.assertEqual([r['staff'] for r in u.rows], [ONE[0]])
        cal = load_workbook(BytesIO(self.client._start_template('calendar')))
        for sample in (book, cal):
            reopened = load_workbook(BytesIO(packed(sample)))
            self.assertEqual(reopened.sheetnames[0], 'How to fill in')
            for tab in reopened.worksheets:
                if tab != reopened.active:
                    self.assertTrue(tab.row_dimensions[2].hidden)
                    self.assertTrue(tab['A3'].font.italic)
                for row in tab.values:
                    self.assertNotIn('odoo', str(row).lower())
        days, shifts = cal.worksheets[1:]
        year = fields.Date.context_today(self.plan).year
        self.assertEqual({c.value.year for c in days['B'][3:]}, {year, year + 1})
        shifts.append(['Night', time(22), '6:00', 30])
        read = self.client._start_upload('calendar', 'Calendar.xlsx', packed(cal))
        self.assertFalse(read.problems)
        self.assertEqual(read.rows['shifts'], [dict(name='Night', start='22:00', end='06:00', row=4, **{'break': 30})])
        self.assertEqual(read.summary['days'], days.max_row - 3)
        shifts.append(['Hours to agree'])
        draft = self.client._start_upload('calendar', 'Calendar.xlsx', packed(cal))
        self.assertFalse(draft.problems)
        self.assertEqual(draft.rows['shifts'][-1], dict(name='Hours to agree', row=5))
        days.append(['Closure', '2027-02-02', '2027-02-01'])
        days.append(['Rest day', 'not a date'])
        shifts.append(['NIGHT', '25:00', '06:00'])
        bad = self.client._start_upload('calendar', 'Calendar.xlsx', packed(cal))
        self.assertEqual(len(bad.problems), 4)
        self.assertFalse(bad.created or read.created)

    def test_12_routes_methods_csrf_and_real_forms(self):
        token = self._login(self.main)
        for path in ('', '/file', '/template'):
            response = self.url_open(START + path, data=dict(csrf_token=token), allow_redirects=False)
            self.assertIn(response.status_code, (404, 405))
        for path in ('/check', '/upload'):
            self.assertIn(self.url_open(START + path, allow_redirects=False).status_code, (404, 405))
            response = self.url_open(START + path, data=dict(csrf_token='expired'), allow_redirects=False)
            self.assertIn(response.status_code, (400, 403))
        self.assertFalse(self.plan._has_start_files())
        raw = workbook([ONE + ['', 'Ignored']], HEADER + ['Unknown'])
        response = self.url_open(START + '/upload', data=dict(csrf_token=token, kind='people'),
                                 files={'file': ('People.xlsx', raw)}, allow_redirects=False)
        self.assertEqual(response.status_code, 303, response.text[:500])
        body = self.url_open(START).text
        self.assertIn('Not used', body)
        self.assertIn('Confirm and save people', body)
        u = self.client._start_page()['people']
        self.assertEqual(self.url_open(START + '/file', params=dict(item=u.id)).content, raw)
        self.assertEqual(self.url_open(START + '/template?kind=people').content[:2], b'PK')
        form = dict(csrf_token=token, item=u.id, revision=u.revision, action='confirm', name='Wrong person')
        self.assertEqual(self.url_open(START + '/check', data=form, allow_redirects=False).status_code, 303)
        self.assertEqual(self._records('hr.employee').name, ONE[1])
        self.assertIn('Confirmed by', self.url_open(START).text)

    def test_13_credentials_in_names_or_unmapped_cells(self):
        for marker in ('pass' + 'word=' + token_urlsafe(13) + 'a1', 'Bearer ' + token_urlsafe(15)):
            with self.assertRaisesRegex(UserError, 'password or key'):
                self.client._start_upload('people', marker + '.xlsx', workbook([ONE]))
            with self.assertRaisesRegex(UserError, 'password or key'):
                self._upload([ONE + [marker]], HEADER[:3] + ['Ignore'])
        self.assertFalse(self.plan._has_start_files())

    def test_kept_files_and_shared_library(self):
        for n in range(6):
            u = self.client._start_upload('pay', f'Month {n}.csv', b'Example')
            self.assertEqual(u.state, 'kept')
            self.assertFalse(u.rows or u.summary or u.attachment_id.public or u.attachment_id.index_content)
        with self.assertRaises(UserError):
            self.client._start_upload('pay', 'Another.csv', b'Example')
        self.client.start_pack_action(u.id, u.revision, 'remove_pay')
        self.assertEqual(len(self.client._start_page()['pay']), 5)
        source = self.client._start_upload('handbook', 'Guide.pdf', b'%PDF-1.4\n%%EOF')
        self.assertEqual(source._name, 'pb.cs.source')
        self.assertEqual(self.client._start_page()['handbooks'], 1)
        self.assertEqual(self.client._source_file(source.id), source)
        self.assertEqual(self.admin._start_download(source.id, handbook=True), source.attachment_id)

    def test_limits_and_failed_apply_rolls_back_structure(self):
        with self.assertRaises(UserError):
            self.client._start_upload('people', 'Large.xlsx', b'x' * (MAX_SIZE + 1))
        with self.assertRaises(UserError):
            self._upload([ONE] * 5001)
        u = self._upload()
        before = self._records('hr.department')
        with patch.object(type(self.env['hr.employee']), 'create', side_effect=UserError('Cannot add person')):
            with self.assertRaises(UserError):
                self.client.start_pack_action(u.id, u.revision, 'confirm')
        self.assertEqual(self._records('hr.department'), before)
        self.assertEqual(u.state, 'read')
        self.assertFalse(u.confirmed_by or u.created)

    def test_04_same_names_and_reserved_numbers_elsewhere(self):
        other = self.env['res.company'].create({'name': 'Elsewhere'})
        dept = self.env['hr.department'].with_company(other).create(dict(name='Packing', company_id=other.id))
        level = self.env['pb.job.level'].create(dict(name='SP Senior', company_id=other.id))
        job = self.env['hr.job'].with_company(other).create(dict(
            name='SP Operator', company_id=other.id, no_of_recruitment=0, pb_level_id=level.id))
        centre = self.env['pb.cost.centre'].create(dict(code='SP99', name='Foreign centre', company_id=other.id))
        person = self.env['hr.employee'].with_company(other).create(dict(
            name='Someone else', company_id=other.id, employee_id=ONE[0], barcode='SP001',
            department_id=dept.id, job_id=job.id))
        headings = HEADER + ['Job title', 'Job level', 'Cost centre code', 'Cost centre name']
        row = ONE + ['', job.name, level.name, centre.code, 'Local centre']
        local = self._upload([row], headings)
        self.assertFalse(local.problems)
        self.assertEqual((local.summary['new'], local.summary['without_badge']), (1, 1))
        self.assertNotIn(other.name, str(local.summary))
        self._confirm(local)
        self.assertEqual(self._records('hr.employee').employee_id, ONE[0])
        self.assertFalse(self._records('hr.employee').barcode)
        self.assertEqual(person.barcode, 'SP001')
        for rec in (dept, level, job, centre, person):
            made = self.env[rec._name].browse(local.created[rec._name])
            self.assertEqual(made.company_id, self.company)
            self.assertNotIn(rec, made)
        self.assertEqual((person.name, person.department_id, person.job_id), ('Someone else', dept, job))
        self.assertEqual((job.pb_level_id, centre.name, dept.pb_cost_centre_id.id), (level, 'Foreign centre', False))

    def test_05_existing_settings_and_shared_level(self):
        headings = HEADER + ['Job title', 'Job level', 'Cost centre code', 'Cost centre name']
        shared = self.env['pb.job.level'].create(dict(name='SP Shared', company_id=False))
        initial = self._upload([ONE + ['', 'SP Handler', 'SP Starter', 'CB', 'Original']], headings)
        self._confirm(initial)
        emp = self.env['hr.employee'].browse(initial.created['hr.employee'])
        team, job = emp.department_id, emp.job_id
        level, centre = job.pb_level_id, team.pb_cost_centre_id
        team.pb_cost_centre_id = False
        u = self._upload([ONE + ['', job.name, shared.name, 'CB', 'Renamed']], headings)
        self.assertEqual(u.summary['unchanged'], 1)
        self.assertFalse(any(u.summary['additions'].values()))
        self.assertEqual(u.summary['changes'], {
            'job': dict(count=1, names=[job.name]), 'code': dict(count=1, names=['Original']),
            'department': dict(count=1, names=[team.name])})
        self._login(self.main)
        page = self.url_open(START).text
        for label in ('Will change', 'Jobs changing level', 'Cost centres changing name',
                      'Teams changing cost centre', 'Original'):
            self.assertIn(label, page)
        self.assertNotIn('No changes', page)
        self._confirm(u)
        self.assertEqual((job.pb_level_id, centre.name, team.pb_cost_centre_id), (shared, 'Renamed', centre))
        self.assertFalse(u.created.get('pb.job.level'))
        for model in ('hr.job', 'pb.cost.centre', 'hr.department'):
            self.assertEqual(len(u.created['before'][model]), 1)
        self._undo(u)
        self.assertEqual((job.pb_level_id, centre.name), (level, 'Original'))
        self.assertFalse(team.pb_cost_centre_id)

    def test_07_staff_numbers_badges_and_undo(self):
        collision = self._upload([ONE, ['SP001', 'Other', 'Packing']])
        self.assertEqual([p['row'] for p in collision.problems if 'same badge' in p['message']], [2, 3])
        rows = [ONE, ['VN/0042', 'Minh', 'Packing'], ['9' * 19, 'Linh', 'Packing'], ['---', 'Mai', 'Packing']]
        first = self._upload(rows)
        self.assertEqual(first.summary['without_badge'], 2)
        self._confirm(first)
        staff = self.env['hr.employee'].browse(first.created['hr.employee'])
        self.assertEqual({e.employee_id: e.barcode for e in staff},
                         {'SP-001': 'SP001', 'VN/0042': 'VN0042', '9' * 19: False, '---': False})
        again = self._upload(rows)
        self.assertEqual((again.summary['new'], again.summary['unchanged']), (0, 4))
        self._confirm(again)
        self.assertFalse(again.created.get('hr.employee'))
        self._undo(again)
        self._undo(first)
        self.assertFalse(staff.exists())

    def test_07_archived_people_jobs_centres_and_clock_clashes(self):
        self.env['hr.job'].with_company(self.company).create(dict(
            name='Old job', company_id=self.company.id, no_of_recruitment=0, active=False))
        self.env['pb.cost.centre'].create(dict(name='Old centre', code='OLD', company_id=self.company.id, active=False))
        staff = self.env['hr.employee'].with_company(self.company)
        archived = staff.create(dict(name='Old staff', employee_id='SP-000', barcode='SP000', company_id=self.company.id))
        archived.active = False
        staff.create(dict(name='Clock owner', pb_clock_code='82001', company_id=self.company.id))
        u = self._upload([ONE + ['', '', '', '82002'], ['SP-002', 'Ari', 'Packing', '', '', '', '82002'],
                          ['sp-000', 'Bo', 'Packing', '', 'Old job', 'OLD', '82001']],
                         HEADER + ['Job title', 'Cost centre code', 'Clock number'])
        self.assertEqual({(p['row'], p['column']) for p in u.problems}, {
            (2, 'Clock number'), (3, 'Clock number'),
            (4, 'Job title'), (4, 'Cost centre code'), (4, 'Staff number')})
        self.assertEqual(sum('administrator to restore' in p['message'] for p in u.problems), 2)
        self.assertIn('This staff number belonged to someone who has left. Ask your administrator.',
                      [p['message'] for p in u.problems])

    def test_07_ambiguous_workplace_and_contract_by_name(self):
        self.env['hr.work.location'].with_company(self.company).create([
            dict(company_id=self.company.id, address_id=self.company.partner_id.id, name='North') for _ in range(2)])
        contract = self.env['hr.contract.type'].create(dict(name='SP Permanent'))
        u = self._upload([[], [], ONE + ['', 'North', contract.name]], HEADER + ['Workplace', 'Contract type'])
        self.assertEqual([(p['row'], p['column']) for p in u.problems], [(4, 'Workplace')])
        self.assertIn('More than one record', u.problems[0]['message'])
        u = self._upload([ONE + ['', contract.name]], HEADER + ['Contract type'])
        self._confirm(u)
        self.assertEqual(self.env['hr.employee'].browse(u.created['hr.employee']).contract_type_id, contract)

    def test_10_department_tree_and_direct_confirm_without_choices(self):
        teams = self.env['hr.department'].with_company(self.company)
        top = teams.create(dict(name='Main', company_id=self.company.id))
        child = teams.create(dict(name='Middle', company_id=self.company.id, parent_id=top.id))
        staffed = teams.create(dict(name='Small', company_id=self.company.id, parent_id=child.id))
        empty = teams.create(dict(name='Spare', company_id=self.company.id))
        self.env['hr.employee'].with_company(self.company).create(dict(
            name='Ari', company_id=self.company.id, department_id=staffed.id))
        u = self._upload()
        extra = {d['id']: d for d in u.summary['extra']}
        for team in (top, child, staffed):
            self.assertEqual(extra[team.id]['people'], 1)
            self.assertFalse(extra[team.id]['removable'])
            with self.assertRaisesRegex(UserError, 'Check the departments'):
                self.client._start_removals(u.id, u.revision, [team.id])
        self.assertTrue(extra[empty.id]['removable'])
        self.assertFalse(u.removals_saved or u.remove_ids)
        self._confirm(u)
        self.assertTrue(all(t.active for t in (top, child, staffed, empty)))

    def test_10_saved_choices_survive_refusal_and_rematch(self):
        teams = self.env['hr.department'].with_company(self.company)
        parent, spare = teams.create([dict(name=n, company_id=self.company.id) for n in ('Parent', 'Spare')])
        child = teams.create(dict(name='Child', parent_id=parent.id, company_id=self.company.id))
        u = self._upload()
        token = self._login(self.main)

        def checked(page):
            return {int(i) for i in html.fromstring(page.content).xpath('//input[@name="remove" and @checked]/@value')}

        initial = self.url_open(START)
        self.assertIn('Tick a department only if you no longer use it. It is hidden, not deleted.', initial.text)
        self.assertIn('Empty departments you may no longer use', initial.text)
        self.assertIn('* must be filled', initial.text)
        self.assertIn('Public holidays are filled in for your country.', initial.text)
        self.assertFalse(checked(initial))
        self.assertTrue({parent.id, child.id, spare.id} <= {int(i) for i in html.fromstring(
            initial.content).xpath('//input[@name="remove"]/@value')})
        form = dict(item=u.id, revision=u.revision, csrf_token=token, action='confirm',
                    removals='1', remove=[parent.id, spare.id])
        refused = self.url_open(START + '/check', data=form, allow_redirects=False)
        self.assertEqual(refused.status_code, 409)
        self.assertIn('Keep the parent department', refused.text)
        self.assertEqual(checked(refused), {spare.id})
        self.assertFalse(html.fromstring(refused.content).xpath(
            '//input[@name="remove" and @value="%s"]' % parent.id))
        self.assertTrue(parent.active and child.active and spare.active)
        self.assertFalse(self._records('hr.employee'))
        form.pop('remove')
        form['action'] = 'match'
        form.update({'column_%s' % i: u.columns[name] for i, name in enumerate(u.column_order)})
        self.assertEqual(self.url_open(START + '/check', data=form, allow_redirects=False).status_code, 303)
        self.assertFalse(checked(self.url_open(START)))
        u.invalidate_recordset()
        self.assertTrue(u.removals_saved)
        self.assertFalse(u.remove_ids)
        self._confirm(u)
        self.assertTrue(parent.active and child.active and spare.active)

    def test_10_paid_by_refresh_allows_undo(self):
        employees = self.env['hr.employee'].sudo()
        u = self._upload()
        self._confirm(u)
        emp = employees.browse(u.created['hr.employee'])
        if hasattr(employees, '_pb_cron_recompute_paid_by'):
            emp.pb_paid_by_stale = True
            employees._pb_cron_recompute_paid_by()
            self.assertFalse(emp.pb_paid_by_stale)
        else:
            # Exercise the five scheme columns even on a minimal install.
            # These are transaction-local test data, never schema changes to HR.
            self.env.flush_all()
            self.env.cr.execute('''CREATE TEMP TABLE start_refresh ON COMMIT DROP AS
                SELECT id, 0 AS pb_paid_by_id, 0 AS pb_paid_by_advance_id, ''::text AS pb_paid_by_rung,
                       TRUE AS pb_paid_by_stale, FALSE AS pb_paid_by_own FROM hr_employee WHERE id=%s''', [emp.id])
            with patch.object(type(employees), '_table', 'start_refresh'):
                before = start_changes._mark(self.env, {'hr.employee': emp.ids})
                self.env.cr.execute('''UPDATE start_refresh SET pb_paid_by_id=1, pb_paid_by_advance_id=2,
                    pb_paid_by_rung='Company', pb_paid_by_stale=FALSE, pb_paid_by_own=TRUE''')
                self.assertEqual(start_changes._mark(self.env, {'hr.employee': emp.ids}), before)
        # Force a different audit stamp even if the whole test ran in one second.
        self.env.flush_all()
        self.env.cr.execute('''UPDATE hr_employee SET write_date=write_date + interval '1 day',
            write_uid=%s WHERE id=%s''', [self.env.ref('base.user_admin').id, emp.id])
        emp.invalidate_recordset(['write_date', 'write_uid'])
        self._undo(u)
        self.assertFalse(emp.exists())

    def test_10_changed_department_and_document_stop_undo(self):
        other = self.env['hr.department'].create(dict(name='Other', company_id=self.company.id))
        u = self._upload()
        self._confirm(u)
        emp = self.env['hr.employee'].browse(u.created['hr.employee'])
        self.env['ir.attachment'].sudo().create(dict(name='Proof.txt', raw=b'Proof',
            res_model='hr.employee', res_id=emp.id, company_id=self.company.id))
        with self.assertRaises(UserError) as error:
            self._undo(u)
        self.assertEqual(str(error.exception), 'People used by documents: 1. Nothing was removed.')
        emp.department_id = other
        with self.assertRaises(UserError) as error:
            self._undo(u)
        self.assertEqual(str(error.exception), 'People changed or deleted since this upload: 1. Nothing was removed.')
        self.assertEqual(emp.department_id, other)

    def test_10_changing_manager_preserves_coach_and_approvers(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Team lead', login='sp-lead@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        staff = self.env['hr.employee'].with_company(self.company)
        lead = staff.create(dict(name='Team lead', company_id=self.company.id, employee_id='SP-LEAD', user_id=user.id))
        old = staff.create(dict(name='Old lead', company_id=self.company.id))
        emp = staff.create(dict(name=ONE[1], company_id=self.company.id, employee_id=ONE[0], parent_id=old.id))
        keys = [key for key in ('coach_id', 'leave_manager_id', 'expense_manager_id') if key in emp._fields]
        before = {key: emp[key].id for key in keys}
        u = self._upload([ONE + ['SP-LEAD']])
        self._confirm(u)
        self.assertEqual(emp.parent_id, lead)
        self.assertEqual({key: emp[key].id for key in keys}, before)
        self.assertTrue(before.items() <= u.created['before']['hr.employee'][str(emp.id)].items())
        self._undo(u)
        self.assertEqual(emp.parent_id, old)
        self.assertEqual({key: emp[key].id for key in keys}, before)

    def test_11_deleted_and_added_template_columns(self):
        book = load_workbook(BytesIO(self.client._start_template('people')))
        sheet = book.worksheets[1]
        sheet.delete_cols(3)  # optional email
        sheet['P1'], sheet['P2'] = 'Special', 'unknown_key'
        sheet.append(ONE + [None] * 12 + ['Ignore me'])
        u = self.client._start_upload('people', 'Modified.xlsx', packed(book))
        self.assertFalse(u.problems)
        self.assertEqual(u.columns['Special'], '')
        self.assertEqual(u.rows, [dict(row=4, staff=ONE[0], name=ONE[1], department=ONE[2])])
        sheet.delete_cols(3)  # required department
        missing = self.client._start_upload('people', 'Missing.xlsx', packed(book))
        self.assertEqual(missing.problems, [dict(row=1, column='Department',
            message='Your file has no Department column.')])
        self.assertEqual([r['row'] for r in missing.rows], [4])

    def test_template_with_many_extra_headings(self):
        book = load_workbook(BytesIO(self.client._start_template('people')))
        sheet = book.worksheets[1]
        extra = ['My heading %s' % i for i in range(1, 15)]
        for index, title in enumerate(extra, len(PEOPLE) + 1):
            sheet.cell(1, index, title)
        sheet.append([ONE[0], ONE[1], '', ONE[2]])
        upload = self.client._start_upload('people', 'Team.xlsx', packed(book))
        self.assertFalse(upload.problems)
        self.assertEqual(upload._ordered_columns()[-len(extra):], extra)
        self.assertEqual(upload._ordered_columns()[0], 'Staff number *')
        self.assertEqual([row['staff'] for row in upload.rows], [ONE[0]])
        self.assertTrue(all(upload.columns[title] == '' for title in extra))

    def test_11_ambiguous_date_without_a_language(self):
        self.main.user_id.lang = False
        client = self.client.with_context(lang=False)
        self.assertFalse(client.env.lang)
        raw = workbook([ONE + ['03/04/2026']], HEADER[:3] + ['Start date'])
        upload = client._start_upload('people', 'Dates.xlsx', raw)
        self.assertEqual(upload.state, 'problems')
        self.assertEqual(upload.problems, [dict(row=2, column='Start date',
            message='We could not tell if 03/04/2026 is 3 April or 4 March. Write it as 2026-04-03 or 2026-03-04.')])

    def test_11_cached_formulas_long_cells_and_dates(self):
        headings = HEADER[:3] + ['Clock number', 'Start date']
        raw = workbook([ONE + ['=40+2', date(2026, 4, 3)], ['SP-002', 'Ari', 'Store', '=1+3', '03/04/2026'],
                        ['SP-003', 'Bo', 'Store', '1' * 501, '2026-04-03'],
                        ['SP-004', 'Mai', 'Store', '', '13/04/2026'],
                        ['SP-005', 'Minh', 'Store', '', '04/13/2026']], headings)
        # openpyxl writes formulas without cached values. Supply just the first result as Excel would.
        output = BytesIO()
        with ZipFile(BytesIO(raw)) as original, ZipFile(output, 'w') as edited:
            for name in original.namelist():
                data = original.read(name)
                if name == 'xl/worksheets/sheet1.xml':
                    self.assertIn(b'<f>40+2</f><v></v>', data)
                    data = data.replace(b'<f>40+2</f><v></v>', b'<f>40+2</f><v>42</v>')
                edited.writestr(name, data)
        u = self.client._start_upload('people', 'Dates.xlsx', output.getvalue())
        self.assertEqual(u.rows[0]['clock'], '42')
        self.assertEqual([r['start'] for r in u.rows],
            ['2026-04-03', '', '2026-04-03', '2026-04-13', '2026-04-13'])
        self.assertEqual({(p['row'], p['column'], p['message']) for p in u.problems}, {
            (3, 'Sheet · D', 'Save the calculated result or enter the value here.'),
            (3, 'Start date', 'We could not tell if 03/04/2026 is 3 April or 4 March. Write it as 2026-04-03 or 2026-03-04.'),
            (4, 'Sheet · D', 'Use at most 500 characters in this cell.')})

    def test_12_anonymous_on_all_routes(self):
        u = self._upload()
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        token = login.xpath('//input[@name="csrf_token"]/@value')[0]
        for path, kwargs in (
            ('', {}), ('/file', dict(params=dict(item=u.id))), ('/template', dict(params=dict(kind='people'))),
            ('/upload', dict(data=dict(kind='people', csrf_token=token), files={'file': ('Other.xlsx', workbook([ONE]))})),
            ('/check', dict(data=dict(action='confirm', csrf_token=token, item=u.id, revision=u.revision)))):
            response = self.url_open(START + path, allow_redirects=False, **kwargs)
            self.assertIn(response.status_code, (302, 303, 401, 403), path)
            if response.is_redirect:
                self.assertIn('/web/login', response.headers['Location'])
            self.assertNotIn(u.name, response.text)
        self.assertEqual(self.client._start_page()['people'], u)
        self.assertFalse(self._records('hr.employee'))

    def test_12_staff_review_uses_selected_company_and_stays_readable_live(self):
        other = self.env['res.company'].create(dict(name='Default office'))
        self.env['pb.cs.plan'].with_company(other)._admin_plan()
        groups = self.env.ref('base.group_user') | self.env.ref('pb_client_setup.group_cs_manager')
        manager = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Setup reader', login='start-review@example.invalid', password=self.password, lang='en_US',
            company_id=other.id, company_ids=[Command.set([other.id, self.company.id])],
            group_ids=[Command.set(groups.ids)]))
        default = self.env['pb.cs.plan'].with_user(manager).with_context(allowed_company_ids=other.ids)
        selected = default.with_context(allowed_company_ids=self.company.ids)
        # The ordinary staff page opens on the default company.
        other_file = default._start_upload('people', 'Default.xlsx', workbook([['DF-1', 'Ada', 'Stores']]))
        u = self._upload()
        self._confirm(u)
        guide = self.client._start_upload('handbook', 'Guide.pdf', b'%PDF-1.4\n%%EOF')
        self.authenticate(manager.login, self.password)
        page = html.fromstring(self.url_open(START).content)
        self.assertEqual(page.xpath('//p[contains(., "You are setting up:")]/b/text()'), [other.name, other.name])
        rows = selected.review_settings()['uploads']
        file = next(row for row in rows if row['id'] == u.id)
        self.assertTrue(file['undo'])
        self.assertEqual(file['company_id'], self.company.id)
        self.assertNotIn(other_file.id, [row['id'] for row in rows])
        with self.assertRaises(AccessError):
            default.start_pack_action(u.id, u.revision, 'undo')
        self.assertEqual(self.url_open(file['url']).content, u.attachment_id.raw)
        denied = self.env['res.company'].create(dict(name='Outside the review'))
        self.assertNotIn(denied, manager.company_ids)
        # A later ORM access check could also return 403. The route must stop
        # the request before passing an unauthorised company to the service.
        with patch.object(type(selected), '_start_download', return_value=u.attachment_id) as download:
            self.assertEqual(self.url_open(file['url']).status_code, 200)
            download.assert_called_once()
            download.reset_mock()
            response = self.url_open(START + '/file', params={'company': denied.id, 'item': u.id})
            self.assertEqual(response.status_code, 403)
            download.assert_not_called()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_settings.live', '1')
        live = selected.review_settings()['uploads']
        by_id = {row['id']: row for row in live}
        self.assertFalse(any(row.get('undo') for row in live))
        self.assertEqual(by_id[u.id]['by'], self.main.user_id.name)
        self.assertTrue(by_id[u.id]['at'] and by_id[u.id]['counts'])
        self.assertEqual(self.url_open(by_id[u.id]['url']).content, u.attachment_id.raw)
        self.assertEqual(self.url_open(by_id['source-%s' % guide.id]['url']).content, guide.attachment_id.raw)
        with self.assertRaisesRegex(UserError, 'live'):
            selected.start_pack_action(u.id, u.revision, 'undo')
        params.set_param('pb_settings.live', False)
        default.with_context(allowed_company_ids=[file['company_id']]).start_pack_action(
            file['id'], file['revision'], 'undo')
        self.assertEqual(u.state, 'removed')
        self.assertEqual(other_file.state, 'read')

    def test_05_change_list_shows_five_names_and_full_total(self):
        centres = self.env['pb.cost.centre'].create([
            dict(name='Old %s' % i, code='SP%s' % i, company_id=self.company.id) for i in range(6)])
        rows = [['SP-%s' % i, 'Person %s' % i, 'Team %s' % i, c.code, 'New %s' % i]
                for i, c in enumerate(centres)]
        u = self._upload(rows, HEADER[:3] + ['Cost centre code', 'Cost centre name'])
        self.assertFalse(u.problems)
        self.assertEqual(u.summary['changes']['code'], dict(count=6, names=centres[:5].mapped('name')))

    def test_07_staff_number_takes_priority_over_badge_and_source(self):
        staff = self.env['hr.employee'].with_company(self.company)
        exact, badge, legacy = staff.create([
            dict(name='First', company_id=self.company.id, employee_id=ONE[0]),
            dict(name='Second', company_id=self.company.id, barcode='SP001'),
            dict(name='Third', company_id=self.company.id, pb_source_ref=ONE[0])])
        u = self._upload()
        self._confirm(u)
        self.assertEqual((exact.name, badge.name, legacy.name), (ONE[1], 'Second', 'Third'))
        self._undo(u)
        exact.employee_id = 'Different'
        u = self._upload()
        self._confirm(u)
        self.assertEqual((exact.name, badge.name, legacy.name), ('First', ONE[1], 'Third'))
        self._undo(u)

    def test_11_calendar_text_dates(self):
        book = load_workbook(BytesIO(self.client._start_template('calendar')))
        days = book.worksheets[1]
        days.append(['Closure', '13/04/2026', '04/14/2026'])
        days.append(['Review', '03/04/2026'])
        u = self.client._start_upload('calendar', 'Dates.xlsx', packed(book))
        self.assertEqual(u.problems, [dict(row=days.max_row, column='Days off',
            message='We could not tell if 03/04/2026 is 3 April or 4 March. Write it as 2026-04-03 or 2026-03-04.')])
        row = u.rows['days'][-2]
        self.assertEqual((row['date'], row['date_to']), ('2026-04-13', '2026-04-14'))

    def test_07_rehire_case_badge_and_active_job(self):
        staff = self.env['hr.employee'].with_company(self.company)
        past = staff.create(dict(name='Former', employee_id=ONE[0], company_id=self.company.id))
        past.active = False
        current, different = staff.create([
            dict(name='Rehired', company_id=self.company.id, employee_id=ONE[0]),
            dict(name='Keep me', company_id=self.company.id, employee_id='12-3', barcode='123')])
        jobs = self.env['hr.job'].with_company(self.company)
        old = jobs.create(dict(name='Old spelling', company_id=self.company.id, no_of_recruitment=0))
        old.active = False
        active = jobs.create(dict(name='OLD SPELLING', company_id=self.company.id, no_of_recruitment=0))
        u = self._upload([[' sp-001 ', ONE[1], ONE[2], '', 'Old spelling', 'SP New level'],
                          ['1-23', 'Ari', ONE[2], ' SP-001 ']], HEADER + ['Job title', 'Job level'])
        self.assertEqual((u.summary['new'], u.summary['without_badge']), (1, 1))
        self._confirm(u)
        added = staff.browse(u.created['hr.employee'])
        self.assertEqual((added.employee_id, added.parent_id, added.barcode), ('1-23', current, False))
        self.assertEqual((current.employee_id, current.job_id, current.name), (ONE[0], active, ONE[1]))
        self.assertEqual((different.name, past.name, past.active), ('Keep me', 'Former', False))
        self.assertEqual(active.pb_level_id.name, 'SP New level')
        self.assertFalse(old.pb_level_id)
        self._assert_job_notice(u)

    def _assert_job_notice(self, upload):
        self.assertEqual(upload.summary['fill_notices'], ['job'])
        self.assertFalse(self.env['pb.cs.answer'].search_count([
            ('plan_id', '=', self.plan.id), ('question_id.bank_key', '=', 'PE-03')]))

    def test_07_job_with_retired_level(self):
        level = self.env['pb.job.level'].create(dict(name='SP Former level', company_id=self.company.id))
        job = self.env['hr.job'].with_company(self.company).create(dict(
            name='SP Sorter', company_id=self.company.id, no_of_recruitment=0, pb_level_id=level.id))
        level.active = False
        u = self._upload([ONE + ['', job.name, 'SP Current level']], HEADER + ['Job title', 'Job level'])
        self._confirm(u)
        self.assertEqual(self._records('hr.employee').job_id, job)
        self.assertEqual(job.pb_level_id.name, 'SP Current level')
        self._assert_job_notice(u)

    def test_07_duplicate_has_one_problem_per_row(self):
        self.env['hr.employee'].with_company(self.company).create(dict(
            name='Already here', company_id=self.company.id, employee_id=ONE[0]))
        u = self._upload([ONE + ['12'], [' sp-001 ', 'Ari', ONE[2], '12']], HEADER[:3] + ['Clock number'])
        self.assertEqual(u.problems, [dict(row=i, column='Staff number',
            message='This staff number appears more than once.') for i in (2, 3)])

    def test_07_ambiguous_active_staff_number(self):
        self.env['hr.employee'].with_company(self.company).create([
            dict(name='First', employee_id=ONE[0], company_id=self.company.id),
            dict(name='Second', employee_id=ONE[0].lower(), company_id=self.company.id)])
        u = self._upload()
        self.assertEqual(u.problems, [dict(row=2, column='Staff number',
            message='Two people already here have this staff number. Ask your administrator.')])

    def test_07_manager_writes_are_batched(self):
        rows = [ONE] + [['B-%03d' % i, 'Worker %s' % i, ONE[2], ONE[0]] for i in range(100)]
        u = self._upload(rows)
        model = type(self.env['hr.employee'])
        write, groups = model.write, []

        def record(employees, values):
            if values.get('parent_id'):
                groups.append(len(employees))
            return write(employees, values)

        with patch.object(model, 'write', record):
            self._confirm(u)
        self.assertEqual(groups, [100])
        self.assertEqual(len(self._records('hr.employee').filtered('parent_id')), 100)

    def test_10_archived_child_protects_parent_even_at_apply(self):
        teams = self.env['hr.department'].with_company(self.company)
        parent, other, child = teams.create([dict(name=name, company_id=self.company.id)
                                              for name in ('Parent', 'Empty', 'Child')])
        child.write({'parent_id': parent.id, 'active': False})
        emp = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Still here', department_id=child.id, company_id=self.company.id))
        self.assertTrue(emp.active)
        self.assertFalse(child.active)
        u = self._upload()
        extra = {d['id']: d for d in u.summary['extra']}
        self.assertEqual((extra[parent.id]['people'], extra[parent.id]['removable']), (1, False))
        self.assertTrue(extra[other.id]['removable'])
        self.client._start_removals(u.id, u.revision, [other.id])
        apply = start_pack.apply_people

        def move_after_recheck(preview, remove, upload_id):
            child.parent_id = other
            self.env.flush_all()
            return apply(preview, remove, upload_id)

        with patch.object(start_pack, 'apply_people', move_after_recheck):
            with self.assertRaisesRegex(UserError, 'A department now has people'):
                self.client.start_pack_action(u.id, u.revision, 'confirm')
        self.assertTrue(other.active)
        self.assertEqual(child.parent_id, parent)
        self.assertEqual(self._records('hr.employee'), emp)

    def test_10_manual_approver_change_blocks_all_undo(self):
        staff = self.env['hr.employee'].with_company(self.company)
        existing = staff.create(dict(name='Original', employee_id=ONE[0], company_id=self.company.id))
        u = self._upload([ONE, ['SP-002', 'Ari', ONE[2]]])
        self._confirm(u)
        added = staff.browse(u.created['hr.employee'])
        if 'leave_manager_id' in staff._fields:
            approver = self.env['res.users'].with_context(no_reset_password=True).create(dict(
                name='Approver', login='start-approver@example.invalid', company_id=self.company.id,
                company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
            field = 'leave_manager_id'
        else:
            field, approver = 'coach_id', existing
        added[field] = approver
        with self.assertRaisesRegex(UserError, 'People changed or deleted'):
            self._undo(u)
        self.assertEqual(added.exists()[field], approver)
        self.assertEqual(existing.name, ONE[1])
        self.assertEqual(u.state, 'confirmed')

    def test_10_new_permit_blocks_undo(self):
        u = self._upload()
        self._confirm(u)
        emp = self.env['hr.employee'].browse(u.created['hr.employee'])
        emp.has_work_permit = b64encode(b'new permit')
        file = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'hr.employee'), ('res_id', '=', emp.id), ('res_field', '=', 'has_work_permit')])
        self.assertEqual(file.raw, b'new permit')
        with self.assertRaisesRegex(UserError, 'Files were added or changed'):
            self._undo(u)
        self.assertTrue(emp.exists())
        self.assertEqual(file.exists().raw, b'new permit')

    def test_10_confirm_time_dependents_and_later_work(self):
        finish = start_changes.Changes.finish
        automatic = []

        def make_attachment(emp):
            return self.env['ir.attachment'].sudo().create(dict(name='Related.txt', raw=b'file',
                res_model='hr.employee', res_id=emp.id, company_id=self.company.id))

        def with_attachment(journal):
            employee = journal.env['hr.employee'].browse(journal.created['hr.employee'])
            automatic.append(make_attachment(employee))
            return finish(journal)

        u = self._upload()
        with patch.object(start_changes.Changes, 'finish', with_attachment):
            self._confirm(u)
        file, = automatic
        self.assertIn(file.id, u.created['came_with']['ir.attachment'])
        emp = self.env['hr.employee'].browse(u.created['hr.employee'])
        with self.assertRaisesRegex(UserError, 'changed or deleted'), self.env.cr.savepoint():
            file.name = 'Changed manually'
            self._undo(u)
        with self.assertRaisesRegex(UserError, 'documents'), self.env.cr.savepoint():
            make_attachment(emp)
            self._undo(u)
        self.assertTrue(file.exists() and emp.exists())
        self._undo(u)
        self.assertFalse(file.exists() or emp.exists())

    def test_11_client_words_are_not_template_keys(self):
        for job in ('staff', 'manager'):
            data = workbook([ONE + [job], ['SP-002', 'Ari', 'Stores', 'Manager']], HEADER[:3] + ['Job title'])
            u = self.client._start_upload('people', 'Own.xlsx', data)
            self.assertFalse(u.problems)
            self.assertEqual([r['staff'] for r in u.rows], [ONE[0], 'SP-002'])
            self.assertEqual(u.rows[0]['job'], job)

    def test_11_removed_keys_moved_keys_and_replaced_example(self):
        for operation in ('delete', 'title', 'replace'):
            book = load_workbook(BytesIO(self.client._start_template('people')))
            sheet = book.worksheets[1]
            if operation == 'replace':
                sheet['A3'], sheet['B3'] = 'SP-002', 'Ari'
            if operation == 'delete':
                sheet.delete_rows(2)
            if operation == 'title':
                sheet.insert_rows(1)
                sheet['A1'] = 'My team'
            sheet.append([ONE[0], ONE[1], '', ONE[2]])
            u = self.client._start_upload('people', 'Team.xlsx', packed(book))
            self.assertEqual([r['staff'] for r in u.rows],
                             ['SP-002', ONE[0]] if operation == 'replace' else [ONE[0]], operation)

    def test_11_uncached_required_cells_show_one_error_each(self):
        book = load_workbook(BytesIO(self.client._start_template('calendar')))
        days, shifts = book.worksheets[1:]
        days.append(['Company day', '=1+1'])
        shifts.append(['=2+2', '08:00', '16:00', 30])
        u = self.client._start_upload('calendar', 'Incomplete.xlsx', packed(book))
        self.assertEqual([p['message'] for p in u.problems],
                         ['Save the calculated result or enter the value here.'] * 2)

    def test_11_only_one_calendar_sheet(self):
        for missing in ('days', 'shifts'):
            book = load_workbook(BytesIO(self.client._start_template('calendar')))
            days, shifts = book.worksheets[1:]
            days.append(['Closed', '2027-03-16'])
            shifts.append(['Late', '16:00', '23:00', 30])
            book.remove(days if missing == 'days' else shifts)
            u = self.client._start_upload('calendar', 'Half.xlsx', packed(book))
            self.assertFalse(u.problems)
            self.assertFalse(u.columns[missing])
            self.assertEqual(u.rows[missing], [])
            self.assertEqual(u.rows['shifts' if missing == 'days' else 'days'][-1]['name'],
                             'Late' if missing == 'days' else 'Closed')

    def test_11_not_used_is_checked_only_for_credentials(self):
        raw = workbook([ONE + ['=3+4', 'x' * 501, '03/04/2026']], HEADER[:3] + ['A', 'B', 'C'])
        u = self.client._start_upload('people', 'Unused.xlsx', raw)
        self.assertFalse(u.problems)
        self.client._start_rematch(u.id, u.revision, dict(u.columns, A='job', B='level', C='start'))
        self.assertEqual({p['column'] for p in u.problems}, {'Sheet · D', 'Sheet · E', 'Start date'})
        self.client._start_rematch(u.id, u.revision, dict(u.columns, A='', B='', C=''))
        self.assertFalse(u.problems)

    def test_12_earlier_confirmation_and_file_order(self):
        first = self._upload()
        self._confirm(first)
        second = self.client._start_upload('people', 'New.xlsx', workbook([ONE + ['', 'Extra']], HEADER + ['Other']))
        second.invalidate_recordset()
        self.assertEqual(second.column_order, HEADER + ['Other'])
        second.column_order = False  # An older upload must also follow the workbook.
        self._login(self.main)
        page = html.fromstring(self.url_open(START).content)
        text = ' '.join(page.text_content().split())
        self.assertIn('Confirmed earlier: People.xlsx · %s ·' % self.main.user_id.name, text)
        self.assertIn('· 1 person', text)
        self.assertNotIn('1 people', text)
        self.assertIn('In your file, no changes', text)
        self.assertNotIn('Check the public holidays.', text)
        labels = page.xpath('//label[contains(@class,"cs-start-match")]')
        required = [name + ' *' for name in HEADER[:3]]
        self.assertEqual([label.find('span').text for label in labels], required + HEADER[3:] + ['Other'])
        for label in labels:
            self.assertEqual([text for text in label.xpath('select/option/text()') if text.endswith(' *')], required)
        self.assertEqual(labels[0].xpath('select/option[@selected]/text()'), ['Staff number *'])

    def test_12_client_and_configure_file_states(self):
        old = self.client._start_upload('people', 'Earlier.xlsx', workbook([ONE]))
        people = self._upload()
        pay = self.client._start_upload('pay', 'Pay.csv', b'Month,Total')
        book = load_workbook(BytesIO(self.client._start_template('calendar')))
        book.worksheets[2].append(['Morning shift', '08:00', '16:00', 30])
        calendar = self.client._start_upload('calendar', 'Days.xlsx', packed(book))
        self.assertFalse(calendar.problems)
        self._login(self.main)

        def check_states(expected):
            page = html.fromstring(self.url_open(START).content.decode())
            review = {r['id']: r['status'] for r in self.plan._start_review(True)}
            for upload, status in expected:
                self.assertEqual(review[upload.id], status)
                if status == 'Replaced':
                    self.assertIn(upload.name + ' · Replaced', ' '.join(page.text_content().split()))
                    self.assertFalse(page.xpath('//a[@href=$url]', url=START + '/file?item=%s' % upload.id))
                else:
                    self.assertEqual(page.xpath('//a[@href=$url]/following-sibling::span[1]/text()',
                                                url=START + '/file?item=%s' % upload.id), [status])
        check_states([(old, 'Replaced'), (people, 'Ready to confirm'), (pay, 'Saved'),
                      (calendar, 'Read · answers filled for you to check')])
        self._confirm(people)
        book.worksheets[1].append(['Closure', '03/04/2027'])
        bad = self.client._start_upload('calendar', 'Check.xlsx', packed(book))
        check_states([(people, 'Confirmed'), (calendar, 'Replaced'), (bad, 'Needs fixing')])

    def test_10_pending_file_recounts_after_undo_and_shows_result(self):
        a = self._upload()
        self._confirm(a)
        old = self._upload()
        b = self._upload()
        self.assertEqual((b.summary['unchanged'], b.summary['new']), (1, 0))
        review = {r['id']: r for r in self.plan._start_review(True)}
        self.assertEqual(review[old.id]['status'], 'Replaced')
        self.assertEqual(review[b.id]['status'], 'Ready to confirm')
        revision = b.revision
        self._undo(a)
        self.assertTrue(b.current)
        self.assertGreater(b.revision, revision)
        self.assertEqual((b.summary['unchanged'], b.summary['new']), (0, 1))
        row = next(r for r in self.plan._start_review(True) if r['id'] == a.id)
        self.assertIn('Removed: 1 person', row['result'])
        self.assertEqual(row['removed_by'], self.admin.env.user.name)
        self.assertRegex(row['removed_at'], r'^\d+ \w+ \d{4}, \d+:\d{2} [ap]m$')
        self._confirm(b)
        self.assertEqual(len(b.created['hr.employee']), 1)

    def test_10_undo_protects_notes_and_tasks(self):
        upload = self._upload()
        self._confirm(upload)
        emp = self._records('hr.employee').with_company(self.company)
        note = emp.message_post(body='Keep this note', message_type='comment', subtype_xmlid='mail.mt_note')
        with self.assertRaisesRegex(UserError, 'Notes or tasks added to these people: 1'):
            self._undo(upload)
        task = emp.activity_schedule('mail.mail_activity_data_todo', summary='Check the roster',
                                     user_id=self.env.uid)
        with self.assertRaisesRegex(UserError, 'Notes or tasks added to these people: 2'):
            self._undo(upload)
        self.assertTrue(note.exists() and task.exists() and emp.exists())
        note.unlink()
        with self.assertRaisesRegex(UserError, 'Notes or tasks added to these people: 1'):
            self._undo(upload)

    def test_10_approval_request_by_model_and_id_blocks_undo(self):
        if 'biz.approval.request' not in self.env:
            self.skipTest('Approval requests are not installed.')
        from odoo.addons.biz_approval_workflow.models.guard import engine_writes
        process = self.env['biz.approval.process'].search([], limit=1)
        if not process:
            self.skipTest('There is no approval process for a request.')
        u = self._upload()
        self._confirm(u)
        employee = self._records('hr.employee')
        with engine_writes():
            request = self.env['biz.approval.request'].with_company(self.company).create(dict(
                title='Review employee', company_id=self.company.id, process_id=process.id,
                res_model=employee._name, res_id=employee.id))
        with self.assertRaisesRegex(UserError, 'Approval requests added: 1'):
            self._undo(u)
        self.assertTrue(employee.exists() and request.exists())

    def test_10_old_journal_explains_manual_removal(self):
        u = self._upload()
        self._confirm(u)
        u.created = {k: v for k, v in u.created.items() if k != 'files'}
        with self.assertRaisesRegex(UserError, 'Remove its records by hand in People and Departments'):
            self._undo(u)
        self.assertTrue(self._records('hr.employee'))

    def test_12_missing_people_count_and_name_limit(self):
        self.env['hr.employee'].with_company(self.company).with_context(salary_simulation=True).create([
            dict(name='Other person %02d' % n, employee_id='OTHER-%02d' % n, company_id=self.company.id)
            for n in range(23)])
        self._upload()
        self._login(self.main)
        doc = html.fromstring(self.url_open(START).content.decode())
        self.assertEqual(len(doc.xpath('//li[starts-with(text(), "Other person ")]')), 20)
        self.assertIn('and 3 more', doc.text_content())
        self.assertEqual(len(doc.xpath('//h3[text()="Already here and not in your file"]')), 1)

    def _public_holiday(self, weeks):
        if ('account.analytic.line' not in self.env or
                'global_leave_id' not in self.env['account.analytic.line']._fields):
            self.skipTest('Public holiday timesheets are not installed.')
        company = self.company.with_company(self.company)
        today = fields.Datetime.today()
        monday = today + timedelta(weeks=weeks, days=-today.weekday())
        return self.env['resource.calendar.leaves'].with_company(company).create(dict(
            name='Company closure', calendar_id=company.resource_calendar_id.id,
            date_from=monday, date_to=monday + timedelta(days=1, hours=23)))

    def test_10_real_holiday_timesheets_on_employee_create(self):
        holiday = self._public_holiday(6)
        upload = self._upload()
        self._confirm(upload)
        lines = self._records('account.analytic.line').filtered(lambda line: line.global_leave_id == holiday)
        self.assertTrue(lines)
        self.assertEqual(lines.employee_id.ids, upload.created['hr.employee'])
        for section in (upload.created, upload.created['came_with'], upload.created['after']):
            self.assertNotIn('account.analytic.line', section)
        self._undo(upload)
        self.assertFalse(lines.exists())
        self.assertTrue(holiday.exists())

    def test_undo_reads_19_0_19_2_0_log_without_current_writer(self):
        departments = self.env['hr.department'].with_company(self.company)
        new, old = departments.create([dict(name=name, company_id=self.company.id)
                                       for name in ('Folding', 'Printing')])
        old.active = False
        env = departments.env
        employee = env['hr.employee'].with_context(salary_simulation=True).create(dict(
            name='Sam Dale', employee_id='OLD-1', company_id=self.company.id, department_id=new.id))
        records = [new, employee, employee.resource_id, employee.version_ids if 'version_ids' in employee._fields
                   else employee.version_id]
        if 'work_contact_id' in employee._fields:
            records.append(employee.work_contact_id)
        created = {r._name: r.ids for r in records if r}
        new.message_post(body='Ready for review', subtype_xmlid='mail.mt_note', message_type='comment')
        files = env['ir.attachment']
        attached = files.create(dict(name='Welcome.txt', raw=b'Welcome', res_model='hr.employee', res_id=employee.id))
        files.create(dict(name='Example.bin', raw=b'Example', res_model='hr.employee', res_id=employee.id,
                          res_field='image_1920', mimetype='application/octet-stream'))
        # Include installed add-ons' automatic links. Freeze the released format
        # and mark rule here, independently of Changes.finish and _mark.
        sources = start_changes._sources(env)
        links = {}
        for _, table, ids, _ in start_changes._references(env, created, sources):
            if ids and table in sources:
                links.setdefault(sources[table], set()).update(ids)
        came_with = {m: sorted(ids) for m, ids in links.items()}
        self.assertIn(attached.id, came_with['ir.attachment'])
        tracked = {m: list(ids) for m, ids in created.items()}
        for model, ids in came_with.items():
            tracked.setdefault(model, []).extend(ids)
        tracked['hr.department'].append(old.id)
        after, work, saved_files = {}, {}, {}
        env.flush_all()
        for model, ids in tracked.items():
            ignored = {'write_date', 'write_uid', 'pb_paid_by_id', 'pb_paid_by_advance_id',
                       'pb_paid_by_rung', 'pb_paid_by_own', 'pb_paid_by_stale'}
            ignored.update(name for name, field in env[model]._fields.items() if field.compute and field.readonly)
            env.cr.execute(SQL("SELECT r.id, md5((to_jsonb(r) - %s::text[])::text) FROM %s r "
                               "WHERE r.id = ANY(%s) ORDER BY r.id",
                               sorted(ignored), SQL.identifier(env[model]._table), sorted(ids)))
            after[model] = {str(key): mark for key, mark in env.cr.fetchall()}
            for source, field in [('mail.message', 'model'), ('mail.activity', 'res_model'),
                                  ('biz.approval.request', 'res_model')]:
                if source in env:
                    rows = env[source].with_context(active_test=False).search([(field, '=', model), ('res_id', 'in', ids)])
                    if rows:
                        work[f'{model}:{source}'] = rows.ids
            for file in files.search([('res_model', '=', model), ('res_id', 'in', ids), ('res_field', '!=', False)]):
                saved_files.setdefault(f'{model}:{file.res_id}', set()).add((file.res_field, file.checksum or ''))
        self.assertTrue(saved_files and work)
        log = {**created, 'before': {'hr.department': {str(old.id): {'active': True}}},
               'after': after, 'work': work, 'came_with': came_with,
               'files': {k: [list(pair) for pair in sorted(v)] for k, v in saved_files.items()}}
        upload = self.env['pb.cs.upload'].create(dict(
            plan_id=self.plan.id, name='Past.xlsx', kind='people', state='confirmed',
            uploaded_by=self.env.uid, confirmed_by=self.env.uid, created=log))
        self._undo(upload)
        self.assertFalse(new.exists() or employee.exists() or attached.exists())
        self.assertTrue(old.active)
        self.assertEqual(upload.state, 'removed')

    def test_holiday_removal_failure_explains_rollback(self):
        holiday = self._public_holiday(6)
        upload = self._upload()
        self._confirm(upload)
        lines = holiday.timesheet_ids.filtered(lambda l: l.employee_id.id in upload.created['hr.employee'])
        self.assertTrue(lines)
        with patch.object(type(lines), 'unlink', side_effect=UserError('In use')):
            with self.assertRaisesRegex(UserError, 'Timesheet lines for public holidays could not be removed. Nothing was changed.'):
                self._undo(upload)
        self.assertEqual(upload.state, 'confirmed')
        self.assertEqual(lines.exists().global_leave_id, holiday)
        self.assertEqual(lines.employee_id.ids, upload.created['hr.employee'])

    def test_10_later_holiday_lines_go_with_the_employee(self):
        upload = self._upload()
        self._confirm(upload)
        holiday = self._public_holiday(7)
        lines = self._records('account.analytic.line').filtered(lambda line: line.global_leave_id == holiday)
        self.assertTrue(lines)
        self.assertEqual(lines.employee_id.ids, upload.created['hr.employee'])
        lines[0].name = 'Updated holiday label'
        self._undo(upload)
        self.assertFalse(lines.exists() or self._records('hr.employee'))
        self.assertTrue(holiday.exists())

    def _undo_after_holiday_change(self, change):
        holiday = self._public_holiday(6)
        upload = self._upload()
        self._confirm(upload)
        employee = self._records('hr.employee')
        original = holiday.timesheet_ids.filtered(lambda line: line.employee_id == employee)
        self.assertTrue(original)
        if change == 'remove':
            holiday.unlink()
            current = original
        else:
            # The Holidays screen submits both dates even on a rename.
            delta = timedelta(days=7 if change == 'move' else 0)
            holiday.write(dict(name='New holiday name',
                date_from=fields.Datetime.to_string(holiday.date_from + delta),
                date_to=fields.Datetime.to_string(holiday.date_to + delta)))
            current = holiday.timesheet_ids.filtered(lambda line: line.employee_id == employee)
            self.assertTrue(current)
        self.assertFalse(original.exists())
        self._undo(upload)
        self.assertEqual(upload.state, 'removed')
        self.assertFalse(employee.exists())
        self.assertFalse(current.exists())
        self.assertEqual(bool(holiday.exists()), change != 'remove')

    def test_10_undo_after_renaming_holiday(self):
        self._undo_after_holiday_change('rename')

    def test_10_undo_after_moving_holiday(self):
        self._undo_after_holiday_change('move')

    def test_10_undo_after_deleting_holiday(self):
        self._undo_after_holiday_change('remove')

    def test_10_ordinary_timesheet_blocks_and_restores_holiday_lines(self):
        holiday = self._public_holiday(6)
        upload = self._upload()
        self._confirm(upload)
        employee = self._records('hr.employee')
        automatic = holiday.timesheet_ids.filtered(lambda line: line.employee_id == employee)
        self.assertTrue(automatic)
        day = holiday.date_from.date() + timedelta(days=3)
        values = holiday._timesheet_prepare_line_values(0, employee, [8], day, 8)
        values.update(name='Work entered by hand', global_leave_id=False, task_id=False)
        work = self.env['account.analytic.line'].sudo().with_company(self.company).create(values)
        with self.assertRaisesRegex(UserError, 'timesheets'):
            self._undo(upload)
        self.assertTrue(employee.exists() and work.exists())
        self.assertEqual(automatic.exists().global_leave_id, holiday)
        self.assertEqual(upload.state, 'confirmed')

    def test_10_holiday_generator_failure_does_not_cancel_confirm(self):
        holiday = self._public_holiday(6)
        upload = self._upload()
        generate = type(holiday)._generate_public_time_off_timesheets

        def fail_after_generation(leaves, employees):
            generate(leaves, employees)
            raise TypeError('Holiday generator failed')

        with self.assertLogs(start_changes.__name__, level='ERROR') as log, patch.object(
                type(holiday), '_generate_public_time_off_timesheets', fail_after_generation):
            self._confirm(upload)
        self.assertIn('upload %s failed to generate holiday timesheets' % upload.id, log.output[0])
        self.assertIn('TypeError', log.output[0])
        self.assertEqual(self._records('hr.employee').ids, upload.created['hr.employee'])
        self.assertFalse(holiday.timesheet_ids)
        self._undo(upload)

    def test_11_two_cell_title_above_client_headings(self):
        headings = ['staff', 'name', 'department', 'email', 'job', 'Manager ID', 'Joining date']
        book = Workbook()
        book.active.append(['ACME', 'Staff list 2026'])
        book.active.append(headings)
        book.active.append(ONE)
        book.active.append(['SP-002', 'Ari', ONE[2], '', 'Sorter', ONE[0], '05/05/2026'])
        u = self.client._start_upload('people', 'Own.xlsx', packed(book))
        self.assertFalse(u.problems)
        self.assertEqual(u.column_order, headings)
        self.assertEqual([u.columns[k] for k in headings], headings[:5] + ['manager', 'start'])
        self.assertEqual((u.rows[1]['manager'], u.rows[1]['start']), (ONE[0], '2026-05-05'))

    def test_11_mixed_key_and_client_headings(self):
        headings = ['staff', 'name', 'department', 'email', 'job', 'Manager ID', 'Joining date']
        u = self._upload([ONE, ['SP-002', 'Ari', ONE[2], '', 'Sorter', ONE[0], '05/05/2026']], headings)
        self.assertFalse(u.problems)
        self.assertEqual(u.column_order, headings)
        self.assertEqual([u.columns[k] for k in headings], headings[:5] + ['manager', 'start'])
        self.assertEqual((u.rows[1]['manager'], u.rows[1]['start']), (ONE[0], '2026-05-05'))

    def test_11_skip_first_nonempty_example_on_all_sheets(self):
        for operation in ('clear', 'insert'):
            for kind in ('people', 'calendar'):
                book = load_workbook(BytesIO(self.client._start_template(kind)))
                for sheet in book.worksheets[1:]:
                    if sheet.max_row > 3:
                        sheet.delete_rows(4, sheet.max_row - 3)
                    if operation == 'clear':
                        for cell in sheet[2]:
                            cell.value = None
                    else:
                        sheet.insert_rows(3)
                if kind == 'people':
                    book.worksheets[1].append([ONE[0], ONE[1], '', ONE[2]])
                else:
                    book.worksheets[1].append(['Closed', '2028-01-12', '', 'Company closure'])
                    book.worksheets[2].append(['Late', '12:00', '20:00', 15])
                u = self.client._start_upload(kind, 'Template.xlsx', packed(book))
                self.assertFalse(u.problems, (operation, kind, u.problems))
                if kind == 'people':
                    self.assertEqual([r['staff'] for r in u.rows], [ONE[0]])
                else:
                    self.assertEqual([r['name'] for r in u.rows['days']], ['Closed'])
                    self.assertEqual([r['name'] for r in u.rows['shifts']], ['Late'])
